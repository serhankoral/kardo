from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Mapping
from uuid import uuid4

from .database import connect
from .security import (
    ActionRequest,
    ActorKind,
    AuthorizationService,
    Capability,
    Principal,
    SecurityError,
    redact_mapping,
)


class TaskError(RuntimeError):
    def __init__(self, code: str, *, status_code: int = 409) -> None:
        super().__init__(code)
        self.code = code
        self.status_code = status_code


@dataclass(frozen=True)
class TaskService:
    database_path: Path
    authorization: AuthorizationService
    clock: Callable[[], float] = time.time

    def create(
        self,
        principal: Principal,
        *,
        resource: str,
        idempotency_key: str,
        request: Mapping[str, object],
        dependencies: tuple[str, ...] = (),
    ) -> tuple[dict[str, object], bool]:
        if not idempotency_key or len(idempotency_key) > 200 or "\x00" in idempotency_key:
            raise TaskError("invalid_idempotency_key", status_code=422)
        if not resource or len(resource) > 512:
            raise TaskError("invalid_resource", status_code=422)
        if len(set(dependencies)) != len(dependencies) or len(dependencies) > 100:
            raise TaskError("invalid_dependencies", status_code=422)
        try:
            request_json = json.dumps(
                request, ensure_ascii=False, separators=(",", ":"), sort_keys=True, allow_nan=False
            )
        except (TypeError, ValueError) as exc:
            raise TaskError("invalid_task_request", status_code=422) from exc
        if len(request_json.encode("utf-8")) > 1_000_000:
            raise TaskError("task_request_too_large", status_code=413)
        digest_input = json.dumps(
            {"request": json.loads(request_json), "dependencies": sorted(dependencies)},
            ensure_ascii=False,
            separators=(",", ":"),
            sort_keys=True,
        )
        request_digest = hashlib.sha256(digest_input.encode("utf-8")).hexdigest()
        self._authorize(
            principal,
            Capability.PROPOSE,
            "task.create",
            resource,
            target=hashlib.sha256(idempotency_key.encode("utf-8")).hexdigest(),
        )
        task_id = str(uuid4())
        now = int(self.clock())
        with connect(self.database_path) as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                existing = connection.execute(
                    "SELECT * FROM tasks WHERE resource = ? AND idempotency_key = ?",
                    (resource, idempotency_key),
                ).fetchone()
                if existing is not None:
                    if existing["request_digest"] != request_digest:
                        raise TaskError("idempotency_key_conflict")
                    connection.commit()
                    return self._record(connection, existing["task_id"]), False

                for dependency_id in dependencies:
                    dependency = connection.execute(
                        "SELECT resource FROM tasks WHERE task_id = ?", (dependency_id,)
                    ).fetchone()
                    if dependency is None:
                        raise TaskError("dependency_not_found", status_code=404)
                    if dependency["resource"] != resource:
                        raise TaskError("dependency_resource_mismatch", status_code=403)

                connection.execute(
                    """INSERT INTO tasks
                       (task_id, resource, idempotency_key, request_digest, request_json,
                        status, created_at, updated_at)
                       VALUES (?, ?, ?, ?, ?, 'queued', ?, ?)""",
                    (task_id, resource, idempotency_key, request_digest, request_json, now, now),
                )
                connection.executemany(
                    "INSERT INTO task_dependencies(task_id, depends_on_task_id) VALUES (?, ?)",
                    ((task_id, dependency_id) for dependency_id in dependencies),
                )
                self._append_event(
                    connection, task_id, "task_created", None, "queued", {}, now
                )
                connection.commit()
                return self._record(connection, task_id), True
            except Exception:
                connection.rollback()
                raise

    def list(self, principal: Principal, resource: str, *, limit: int = 100) -> list[dict[str, object]]:
        if not 1 <= limit <= 200:
            raise TaskError("invalid_limit", status_code=422)
        self._authorize(principal, Capability.READ, "task.list", resource)
        with connect(self.database_path) as connection:
            rows = connection.execute(
                "SELECT task_id FROM tasks WHERE resource = ? ORDER BY created_at DESC, task_id LIMIT ?",
                (resource, limit),
            ).fetchall()
            return [self._record(connection, row["task_id"]) for row in rows]

    def get(self, principal: Principal, task_id: str) -> dict[str, object]:
        with connect(self.database_path) as connection:
            row = connection.execute("SELECT resource FROM tasks WHERE task_id = ?", (task_id,)).fetchone()
            if row is None:
                raise TaskError("task_not_found", status_code=404)
            self._authorize(principal, Capability.READ, "task.read", row["resource"], target=task_id)
            result = self._record(connection, task_id)
            result["events"] = [
                {
                    **dict(event),
                    "details": json.loads(event["details_json"]),
                }
                for event in connection.execute(
                    """SELECT sequence, event_type, from_status, to_status, details_json, occurred_at
                       FROM task_events WHERE task_id = ? ORDER BY sequence""",
                    (task_id,),
                ).fetchall()
            ]
            result["subtasks"] = [
                dict(subtask)
                for subtask in connection.execute(
                    """SELECT subtask_id, ordinal, title, status, created_at, updated_at
                       FROM task_subtasks WHERE task_id = ? ORDER BY ordinal""",
                    (task_id,),
                ).fetchall()
            ]
            return result

    def resource_for(self, task_id: str) -> str:
        with connect(self.database_path) as connection:
            row = connection.execute("SELECT resource FROM tasks WHERE task_id = ?", (task_id,)).fetchone()
            if row is None:
                raise TaskError("task_not_found", status_code=404)
            return row["resource"]

    def add_subtask(self, principal: Principal, task_id: str, title: str) -> dict[str, object]:
        if not title.strip() or len(title) > 500:
            raise TaskError("invalid_subtask_title", status_code=422)
        resource = self.resource_for(task_id)
        self._authorize(principal, Capability.PROPOSE, "task.subtask.create", resource, target=task_id)
        with connect(self.database_path) as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                task = self._task_row(connection, task_id)
                if task["resource"] != resource:
                    raise TaskError("task_resource_changed")
                if task["status"] not in {"queued", "paused"}:
                    raise TaskError("subtasks_require_queued_or_paused_task")
                ordinal = connection.execute(
                    "SELECT COALESCE(MAX(ordinal), 0) + 1 FROM task_subtasks WHERE task_id = ?",
                    (task_id,),
                ).fetchone()[0]
                subtask_id = str(uuid4())
                now = int(self.clock())
                connection.execute(
                    """INSERT INTO task_subtasks
                       (subtask_id, task_id, ordinal, title, status, created_at, updated_at)
                       VALUES (?, ?, ?, ?, 'queued', ?, ?)""",
                    (subtask_id, task_id, ordinal, title.strip(), now, now),
                )
                self._append_event(
                    connection, task_id, "subtask_created", task["status"], task["status"],
                    {"subtask_id": subtask_id, "ordinal": ordinal}, now,
                )
                connection.commit()
                return {"subtask_id": subtask_id, "task_id": task_id, "ordinal": ordinal, "title": title.strip(), "status": "queued"}
            except Exception:
                connection.rollback()
                raise

    def claim(
        self,
        task_id: str,
        *,
        principal: Principal,
        approval_token: str,
        lease_seconds: int = 300,
        approval_scope: tuple[str, ...] = (),
    ) -> dict[str, object]:
        if principal.kind is not ActorKind.BACKEND:
            raise SecurityError("execution_actor_denied")
        if not 10 <= lease_seconds <= 3600:
            raise TaskError("invalid_lease_seconds", status_code=422)
        with connect(self.database_path) as connection:
            task = self._task_row(connection, task_id)
            dependency_count = connection.execute(
                """SELECT COUNT(*) FROM task_dependencies d JOIN tasks dependency
                   ON dependency.task_id = d.depends_on_task_id
                   WHERE d.task_id = ? AND dependency.status <> 'completed'""",
                (task_id,),
            ).fetchone()[0]
        if dependency_count:
            raise TaskError("task_dependencies_incomplete")
        self._authorize(
            principal,
            Capability.EXECUTE,
            "task.execute",
            task["resource"],
            target=task_id,
            arguments=(task["request_digest"], *approval_scope),
            approval_token=approval_token,
        )
        now = int(self.clock())
        lease_token = secrets.token_urlsafe(32)
        with connect(self.database_path) as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                current = self._task_row(connection, task_id)
                if current["status"] != "queued":
                    raise TaskError("task_not_queued")
                dependency_count = connection.execute(
                    """SELECT COUNT(*) FROM task_dependencies d JOIN tasks dependency
                       ON dependency.task_id = d.depends_on_task_id
                       WHERE d.task_id = ? AND dependency.status <> 'completed'""",
                    (task_id,),
                ).fetchone()[0]
                if dependency_count:
                    raise TaskError("task_dependencies_incomplete")
                self._transition(
                    connection, current, "running", "task_claimed", {}, now,
                    lease_token=lease_token, lease_expires_at=now + lease_seconds,
                )
                connection.commit()
                record = self._record(connection, task_id)
                record["lease_token"] = lease_token
                return record
            except Exception:
                connection.rollback()
                raise

    def finish(
        self,
        task_id: str,
        *,
        lease_token: str,
        status: str,
        result: object = None,
        error: object = None,
    ) -> dict[str, object]:
        if status not in {"completed", "failed", "paused", "blocked", "needs_approval", "cancelled"}:
            raise TaskError("invalid_finish_status", status_code=422)
        result_json = self._json_optional(result)
        error_json = self._json_optional(redact_mapping(error))
        now = int(self.clock())
        with connect(self.database_path) as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                task = self._task_row(connection, task_id)
                if task["status"] != "running" or not task["lease_token"] or not hmac.compare_digest(task["lease_token"], lease_token):
                    raise TaskError("task_lease_mismatch")
                if task["lease_expires_at"] <= now:
                    raise TaskError("task_lease_expired")
                self._transition(
                    connection, task, status, "task_finished", {}, now,
                    lease_token=None, lease_expires_at=None,
                    result_json=result_json, error_json=error_json,
                )
                connection.commit()
                return self._record(connection, task_id)
            except Exception:
                connection.rollback()
                raise

    def resume(self, principal: Principal, task_id: str) -> dict[str, object]:
        resource = self.resource_for(task_id)
        self._authorize(principal, Capability.PROPOSE, "task.resume", resource, target=task_id)
        with connect(self.database_path) as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                task = self._task_row(connection, task_id)
                if task["resource"] != resource:
                    raise TaskError("task_resource_changed")
                if task["status"] not in {"paused", "blocked", "needs_approval", "interrupted"}:
                    raise TaskError("task_not_resumable")
                incomplete = connection.execute(
                    """SELECT COUNT(*) FROM task_dependencies d JOIN tasks dependency
                       ON dependency.task_id = d.depends_on_task_id
                       WHERE d.task_id = ? AND dependency.status <> 'completed'""",
                    (task_id,),
                ).fetchone()[0]
                if incomplete:
                    raise TaskError("task_dependencies_incomplete")
                self._transition(connection, task, "queued", "task_resumed", {}, int(self.clock()))
                connection.commit()
                return self._record(connection, task_id)
            except Exception:
                connection.rollback()
                raise

    def cancel(self, principal: Principal, task_id: str) -> dict[str, object]:
        resource = self.resource_for(task_id)
        self._authorize(principal, Capability.PROPOSE, "task.cancel", resource, target=task_id)
        with connect(self.database_path) as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                task = self._task_row(connection, task_id)
                if task["resource"] != resource:
                    raise TaskError("task_resource_changed")
                if task["status"] not in {"queued", "paused", "blocked", "needs_approval", "interrupted"}:
                    raise TaskError("task_not_cancellable")
                self._transition(connection, task, "cancelled", "task_cancelled", {}, int(self.clock()))
                connection.commit()
                return self._record(connection, task_id)
            except Exception:
                connection.rollback()
                raise

    def recover_expired(self) -> int:
        now = int(self.clock())
        recovered = 0
        with connect(self.database_path) as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                rows = connection.execute(
                    "SELECT * FROM tasks WHERE status = 'running' AND lease_expires_at <= ? ORDER BY task_id",
                    (now,),
                ).fetchall()
                for task in rows:
                    self._transition(connection, task, "interrupted", "task_lease_expired", {}, now)
                    recovered += 1
                connection.commit()
                return recovered
            except Exception:
                connection.rollback()
                raise

    def _authorize(
        self,
        principal: Principal,
        capability: Capability,
        operation: str,
        resource: str,
        *,
        target: str = "",
        arguments: tuple[str, ...] = (),
        approval_token: str | None = None,
    ) -> None:
        self.authorization.authorize(
            principal,
            ActionRequest(capability, operation, resource, target=target, arguments=arguments),
            approval_token=approval_token,
        )

    @staticmethod
    def _task_row(connection, task_id: str):
        row = connection.execute("SELECT * FROM tasks WHERE task_id = ?", (task_id,)).fetchone()
        if row is None:
            raise TaskError("task_not_found", status_code=404)
        return row

    @staticmethod
    def _append_event(connection, task_id, event_type, from_status, to_status, details, now):
        sequence = connection.execute(
            "SELECT COALESCE(MAX(sequence), 0) + 1 FROM task_events WHERE task_id = ?", (task_id,)
        ).fetchone()[0]
        connection.execute(
            """INSERT INTO task_events
               (task_id, sequence, event_type, from_status, to_status, details_json, occurred_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (task_id, sequence, event_type, from_status, to_status, json.dumps(details, separators=(",", ":")), now),
        )

    def _transition(
        self, connection, task, to_status, event_type, details, now,
        *, lease_token=None, lease_expires_at=None, result_json=None, error_json=None,
    ) -> None:
        allowed = {
            "queued": {"running", "cancelled"},
            "running": {"paused", "blocked", "needs_approval", "interrupted", "completed", "failed", "cancelled"},
            "paused": {"queued", "cancelled"},
            "blocked": {"queued", "cancelled"},
            "needs_approval": {"queued", "cancelled"},
            "interrupted": {"queued", "cancelled"},
            "completed": set(), "failed": set(), "cancelled": set(),
        }
        from_status = task["status"]
        if to_status not in allowed[from_status]:
            raise TaskError("invalid_task_transition")
        cursor = connection.execute(
            """UPDATE tasks SET status = ?, updated_at = ?, version = version + 1,
                      lease_token = ?, lease_expires_at = ?, result_json = COALESCE(?, result_json),
                      error_json = COALESCE(?, error_json)
               WHERE task_id = ? AND version = ?""",
            (to_status, now, lease_token, lease_expires_at, result_json, error_json, task["task_id"], task["version"]),
        )
        if cursor.rowcount != 1:
            raise TaskError("task_version_conflict")
        self._append_event(connection, task["task_id"], event_type, from_status, to_status, details, now)

    def _record(self, connection, task_id: str) -> dict[str, object]:
        task = self._task_row(connection, task_id)
        dependencies = connection.execute(
            "SELECT depends_on_task_id FROM task_dependencies WHERE task_id = ? ORDER BY depends_on_task_id",
            (task_id,),
        ).fetchall()
        return {
            "task_id": task["task_id"],
            "resource": task["resource"],
            "request": json.loads(task["request_json"]),
            "status": task["status"],
            "created_at": task["created_at"],
            "updated_at": task["updated_at"],
            "version": task["version"],
            "dependencies": [row["depends_on_task_id"] for row in dependencies],
            "result": json.loads(task["result_json"]) if task["result_json"] else None,
            "error": json.loads(task["error_json"]) if task["error_json"] else None,
        }

    @staticmethod
    def _json_optional(value: object) -> str | None:
        if value is None:
            return None
        try:
            encoded = json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        except (TypeError, ValueError) as exc:
            raise TaskError("invalid_task_result", status_code=422) from exc
        if len(encoded.encode("utf-8")) > 1_000_000:
            raise TaskError("task_result_too_large", status_code=413)
        return encoded
