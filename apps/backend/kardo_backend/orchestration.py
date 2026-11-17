from __future__ import annotations

import hashlib
import hmac
import json
import re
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
)


_STEP_ID = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}\Z")
_STEP_KINDS = {"inspect", "change", "test", "review"}
_RUN_STATES = {"planning", "awaiting_approval", "ready", "running", "completed", "failed", "blocked"}


class OrchestrationError(RuntimeError):
    def __init__(self, code: str, *, status_code: int = 409) -> None:
        super().__init__(code)
        self.code = code
        self.status_code = status_code


class PlanValidationError(OrchestrationError):
    def __init__(self, code: str) -> None:
        super().__init__(code, status_code=422)


@dataclass(frozen=True)
class ValidatedPlan:
    value: dict[str, object]
    canonical_json: str
    digest: str


def validate_planner_output(value: object) -> ValidatedPlan:
    """Validate untrusted planning data; plans contain no executable authority."""
    if not isinstance(value, dict) or set(value) != {"title", "summary", "steps"}:
        raise PlanValidationError("plan_schema_invalid")
    title = value["title"]
    summary = value["summary"]
    steps = value["steps"]
    if not isinstance(title, str) or not title.strip() or len(title) > 200:
        raise PlanValidationError("plan_title_invalid")
    if not isinstance(summary, str) or not summary.strip() or len(summary) > 4_000:
        raise PlanValidationError("plan_summary_invalid")
    if not isinstance(steps, list) or not 1 <= len(steps) <= 100:
        raise PlanValidationError("plan_steps_invalid")

    normalized_steps: list[dict[str, object]] = []
    by_id: dict[str, dict[str, object]] = {}
    for step in steps:
        if not isinstance(step, dict) or set(step) != {"id", "title", "description", "kind", "depends_on"}:
            raise PlanValidationError("plan_step_schema_invalid")
        step_id, step_title = step["id"], step["title"]
        description, kind, dependencies = step["description"], step["kind"], step["depends_on"]
        if not isinstance(step_id, str) or not _STEP_ID.fullmatch(step_id):
            raise PlanValidationError("plan_step_id_invalid")
        if step_id in by_id:
            raise PlanValidationError("plan_step_id_duplicate")
        if not isinstance(step_title, str) or not step_title.strip() or len(step_title) > 200:
            raise PlanValidationError("plan_step_title_invalid")
        if not isinstance(description, str) or len(description) > 4_000:
            raise PlanValidationError("plan_step_description_invalid")
        if not isinstance(kind, str) or kind not in _STEP_KINDS:
            raise PlanValidationError("plan_step_kind_invalid")
        if not isinstance(dependencies, list) or len(dependencies) > 100:
            raise PlanValidationError("plan_dependencies_invalid")
        if any(not isinstance(item, str) or not _STEP_ID.fullmatch(item) for item in dependencies):
            raise PlanValidationError("plan_dependencies_invalid")
        if len(set(dependencies)) != len(dependencies) or step_id in dependencies:
            raise PlanValidationError("plan_dependencies_invalid")
        normalized = {
            "id": step_id,
            "title": step_title.strip(),
            "description": description,
            "kind": kind,
            "depends_on": sorted(dependencies),
        }
        by_id[step_id] = normalized
        normalized_steps.append(normalized)

    if any(dependency not in by_id for step in normalized_steps for dependency in step["depends_on"]):
        raise PlanValidationError("plan_dependency_not_found")
    _assert_acyclic(normalized_steps)
    normalized_value = {"title": title.strip(), "summary": summary.strip(), "steps": normalized_steps}
    try:
        canonical = json.dumps(
            normalized_value, ensure_ascii=False, sort_keys=True,
            separators=(",", ":"), allow_nan=False,
        )
    except (TypeError, ValueError) as exc:
        raise PlanValidationError("plan_schema_invalid") from exc
    if len(canonical.encode("utf-8")) > 256_000:
        raise PlanValidationError("plan_too_large")
    return ValidatedPlan(normalized_value, canonical, hashlib.sha256(canonical.encode("utf-8")).hexdigest())


def _assert_acyclic(steps: list[dict[str, object]]) -> None:
    dependencies = {step["id"]: set(step["depends_on"]) for step in steps}
    visited: set[str] = set()
    active: set[str] = set()

    def visit(step_id: str) -> None:
        if step_id in active:
            raise PlanValidationError("plan_dependency_cycle")
        if step_id in visited:
            return
        active.add(step_id)
        for dependency in dependencies[step_id]:
            visit(dependency)
        active.remove(step_id)
        visited.add(step_id)

    for step_id in dependencies:
        visit(step_id)


@dataclass(frozen=True)
class OrchestrationService:
    database_path: Path
    authorization: AuthorizationService
    clock: Callable[[], float] = time.time

    def start(self, principal: Principal, task_id: str) -> dict[str, object]:
        resource = self._resource_for(task_id)
        self.authorization.authorize(
            principal,
            ActionRequest(Capability.PROPOSE, "orchestrator.start", resource, target=task_id),
        )
        now = int(self.clock())
        with connect(self.database_path) as connection:
            connection.execute("BEGIN IMMEDIATE")
            task = connection.execute("SELECT status FROM tasks WHERE task_id=?", (task_id,)).fetchone()
            if task is None:
                raise OrchestrationError("task_not_found", status_code=404)
            existing = connection.execute(
                "SELECT * FROM orchestration_runs WHERE task_id=?", (task_id,)
            ).fetchone()
            if existing is not None:
                connection.commit()
                return self._run_record(existing)
            if task["status"] != "queued":
                raise OrchestrationError("task_not_queued")
            dependencies = connection.execute(
                """SELECT COUNT(*) FROM task_dependencies d JOIN tasks dependency
                   ON dependency.task_id=d.depends_on_task_id
                   WHERE d.task_id=? AND dependency.status <> 'completed'""",
                (task_id,),
            ).fetchone()[0]
            if dependencies:
                raise OrchestrationError("task_dependencies_incomplete")
            connection.execute(
                """INSERT INTO orchestration_runs
                   (task_id, state, planner_role, created_at, updated_at)
                   VALUES (?, 'planning', 'planner', ?, ?)""",
                (task_id, now, now),
            )
            self._event(connection, task_id, None, "planning_started", {"role": "planner"}, now)
            connection.commit()
            return self.get(task_id, principal=principal)

    def submit_plan(
        self, principal: Principal, task_id: str, planner_output: object
    ) -> dict[str, object]:
        resource = self._resource_for(task_id)
        self.authorization.authorize(
            principal,
            ActionRequest(Capability.PROPOSE, "plan.propose", resource, target=task_id),
        )
        try:
            plan = validate_planner_output(planner_output)
        except PlanValidationError as error:
            self._reject_output(task_id, error.code)
            raise
        now = int(self.clock())
        plan_id = str(uuid4())
        with connect(self.database_path) as connection:
            connection.execute("BEGIN IMMEDIATE")
            run = self._run_row(connection, task_id)
            if run["state"] != "planning":
                raise OrchestrationError("plan_not_expected")
            connection.execute(
                """INSERT INTO plans(plan_id, task_id, digest, plan_json, status, created_at, updated_at)
                   VALUES (?, ?, ?, ?, 'validated', ?, ?)""",
                (plan_id, task_id, plan.digest, plan.canonical_json, now, now),
            )
            connection.execute(
                """UPDATE orchestration_runs SET state='awaiting_approval', plan_id=?,
                   reason_code=NULL, updated_at=? WHERE task_id=?""",
                (plan_id, now, task_id),
            )
            self._event(connection, task_id, plan_id, "plan_validated", {"digest": plan.digest}, now)
            connection.commit()
        return self.get(task_id, principal=principal)

    def approve_plan(
        self, backend_principal: Principal, plan_id: str, approval_token: str
    ) -> dict[str, object]:
        plan_record = self._plan_row_by_id(plan_id)
        resource = self._resource_for(plan_record["task_id"])
        action = ActionRequest(
            Capability.ADMIN,
            "plan.approve",
            resource,
            target=plan_id,
            arguments=(plan_record["digest"],),
        )
        self.authorization.authorize(backend_principal, action, approval_token=approval_token)
        now = int(self.clock())
        with connect(self.database_path) as connection:
            connection.execute("BEGIN IMMEDIATE")
            plan = connection.execute("SELECT * FROM plans WHERE plan_id=?", (plan_id,)).fetchone()
            run = self._run_row(connection, plan["task_id"])
            if plan["status"] != "validated" or run["state"] != "awaiting_approval":
                raise OrchestrationError("plan_not_awaiting_approval")
            connection.execute(
                "UPDATE plans SET status='approved', updated_at=? WHERE plan_id=?",
                (now, plan_id),
            )
            connection.execute(
                "UPDATE orchestration_runs SET state='ready', updated_at=? WHERE task_id=?",
                (now, plan["task_id"]),
            )
            self._event(connection, plan["task_id"], plan_id, "plan_approved", {"digest": plan["digest"]}, now)
            connection.commit()
        return self.get(plan_record["task_id"], principal=backend_principal)

    def approve_plan_by_user(
        self, user_principal: Principal, task_id: str, plan_id: str
    ) -> dict[str, object]:
        """Consume a one-use approval for the exact displayed plan digest."""
        plan = self._plan_row_by_id(plan_id)
        if str(plan["task_id"]) != task_id:
            raise OrchestrationError("plan_not_found", status_code=404)
        resource = self._resource_for(task_id)
        if plan["status"] == "approved":
            return self.get(task_id, principal=user_principal)
        if plan["status"] != "validated":
            raise OrchestrationError("plan_not_awaiting_approval")
        action = ActionRequest(
            Capability.ADMIN,
            "plan.approve",
            resource,
            target=plan_id,
            arguments=(str(plan["digest"]),),
        )
        issued = self.authorization.issue_approval(user_principal, action)
        backend_principal = Principal(ActorKind.BACKEND, frozenset({resource}))
        try:
            return self.approve_plan(backend_principal, plan_id, issued.token)
        except Exception:
            self.authorization.revoke_approval(user_principal, issued.approval_id)
            raise

    def mark_execution_started(self, task_id: str, *, lease_token: str) -> dict[str, object]:
        now = int(self.clock())
        with connect(self.database_path) as connection:
            connection.execute("BEGIN IMMEDIATE")
            run = self._run_row(connection, task_id)
            task = connection.execute("SELECT * FROM tasks WHERE task_id=?", (task_id,)).fetchone()
            if run["state"] != "ready" or task is None or task["status"] != "running":
                raise OrchestrationError("task_not_claimed")
            if (
                not isinstance(lease_token, str) or not task["lease_token"]
                or not hmac.compare_digest(lease_token, task["lease_token"])
                or task["lease_expires_at"] <= now
            ):
                raise OrchestrationError("task_lease_mismatch", status_code=403)
            lease_digest = hashlib.sha256(lease_token.encode("utf-8")).hexdigest()
            connection.execute(
                "UPDATE orchestration_runs SET state='running', lease_digest=?, updated_at=? WHERE task_id=?",
                (lease_digest, now, task_id),
            )
            self._event(connection, task_id, run["plan_id"], "execution_started", {}, now)
            connection.commit()
        return self._run_record(self._run_row_by_task(task_id))

    def finish(self, task_id: str, *, lease_token: str) -> dict[str, object]:
        now = int(self.clock())
        token_digest = hashlib.sha256(lease_token.encode("utf-8")).hexdigest()
        with connect(self.database_path) as connection:
            connection.execute("BEGIN IMMEDIATE")
            run = self._run_row(connection, task_id)
            task = connection.execute("SELECT status FROM tasks WHERE task_id=?", (task_id,)).fetchone()
            if run["state"] != "running" or not hmac.compare_digest(run["lease_digest"] or "", token_digest):
                raise OrchestrationError("execution_not_tracked", status_code=403)
            if task is None or task["status"] not in {"completed", "failed", "blocked", "cancelled"}:
                raise OrchestrationError("task_not_finished")
            state = task["status"]
            reason = "task_cancelled" if task["status"] == "cancelled" else None
            connection.execute(
                "UPDATE orchestration_runs SET state=?, reason_code=?, lease_digest=NULL, updated_at=? WHERE task_id=?",
                (state, reason, now, task_id),
            )
            self._event(connection, task_id, run["plan_id"], "run_finished", {"state": task["status"]}, now)
            connection.commit()
        return self._run_record(self._run_row_by_task(task_id))

    def get(self, task_id: str, *, principal: Principal) -> dict[str, object]:
        resource = self._resource_for(task_id)
        self.authorization.authorize(
            principal,
            ActionRequest(Capability.READ, "orchestrator.read", resource, target=task_id),
        )
        return self._run_record(self._run_row_by_task(task_id))

    def _reject_output(self, task_id: str, reason: str) -> None:
        now = int(self.clock())
        with connect(self.database_path) as connection:
            connection.execute("BEGIN IMMEDIATE")
            run = self._run_row(connection, task_id)
            if run["state"] == "planning":
                connection.execute(
                    "UPDATE orchestration_runs SET state='blocked', reason_code=?, updated_at=? WHERE task_id=?",
                    (reason, now, task_id),
                )
                self._event(connection, task_id, None, "planner_output_rejected", {"reason_code": reason}, now)
            connection.commit()

    def _resource_for(self, task_id: str) -> str:
        with connect(self.database_path) as connection:
            row = connection.execute("SELECT resource FROM tasks WHERE task_id=?", (task_id,)).fetchone()
        if row is None:
            raise OrchestrationError("task_not_found", status_code=404)
        return row["resource"]

    def _plan_row_by_id(self, plan_id: str):
        with connect(self.database_path) as connection:
            row = connection.execute("SELECT * FROM plans WHERE plan_id=?", (plan_id,)).fetchone()
        if row is None:
            raise OrchestrationError("plan_not_found", status_code=404)
        return row

    def _run_row_by_task(self, task_id: str):
        with connect(self.database_path) as connection:
            return self._run_row(connection, task_id)

    @staticmethod
    def _run_row(connection, task_id: str):
        row = connection.execute("SELECT * FROM orchestration_runs WHERE task_id=?", (task_id,)).fetchone()
        if row is None:
            raise OrchestrationError("orchestration_not_started", status_code=404)
        return row

    def _run_record(self, run) -> dict[str, object]:
        result: dict[str, object] = {
            "task_id": run["task_id"],
            "state": run["state"],
            "planner_role": run["planner_role"],
            "reason_code": run["reason_code"],
            "plan": None,
        }
        if run["plan_id"]:
            with connect(self.database_path) as connection:
                plan = connection.execute(
                    "SELECT digest, plan_json, status FROM plans WHERE plan_id=?",
                    (run["plan_id"],),
                ).fetchone()
            if plan:
                result["plan"] = {
                    **json.loads(plan["plan_json"]),
                    "plan_id": run["plan_id"],
                    "digest": plan["digest"],
                    "status": plan["status"],
                }
        return result

    @staticmethod
    def _event(connection, task_id: str, plan_id: str | None, event_type: str,
               details: Mapping[str, object], now: int) -> None:
        connection.execute(
            """INSERT INTO orchestration_events(task_id, plan_id, event_type, details_json, occurred_at)
               VALUES (?, ?, ?, ?, ?)""",
            (task_id, plan_id, event_type, json.dumps(details, sort_keys=True, separators=(",", ":")), now),
        )
