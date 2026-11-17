from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import time
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable

from .database import connect


_SCOPES = {"task": "task_id", "agent": "agent_id", "model": "model_id"}
_MAX_TOKENS = 2**63 - 1
_ID = re.compile(r"[^\x00-\x1f\x7f]{1,512}\Z")


class AccountingError(RuntimeError):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class BudgetDecision:
    allowed: bool
    code: str
    operation_id: str


@dataclass(frozen=True)
class ContextObservation:
    fingerprint: str
    duplicate: bool
    seen_count: int


def context_fingerprint(prompt: str, context: Iterable[str] = ()) -> str:
    """Hash normalized context without retaining prompt or context contents."""
    if not isinstance(prompt, str):
        raise AccountingError("invalid_context")
    context_items = list(context)
    if not all(isinstance(item, str) for item in context_items):
        raise AccountingError("invalid_context")
    def normalize(value: str) -> str:
        lines = value.replace("\r\n", "\n").replace("\r", "\n")
        return unicodedata.normalize("NFKC", lines)

    payload = json.dumps(
        {"prompt": normalize(prompt), "context": [normalize(item) for item in context_items]},
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class TokenAccountingService:
    database_path: Path
    clock: Callable[[], float] = time.time

    def set_budget(
        self,
        scope_type: str,
        scope_id: str,
        *,
        input_tokens: int | None = None,
        output_tokens: int | None = None,
        total_tokens: int | None = None,
    ) -> None:
        self._scope(scope_type, scope_id)
        self._limits(input_tokens, output_tokens, total_tokens)
        if input_tokens is output_tokens is total_tokens is None:
            raise AccountingError("empty_budget")
        with connect(self.database_path) as connection:
            connection.execute(
                """INSERT INTO token_budgets
                   (scope_type, scope_id, input_limit, output_limit, total_limit, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?)
                   ON CONFLICT(scope_type, scope_id) DO UPDATE SET
                     input_limit=excluded.input_limit, output_limit=excluded.output_limit,
                     total_limit=excluded.total_limit, updated_at=excluded.updated_at""",
                (scope_type, scope_id, input_tokens, output_tokens, total_tokens, int(self.clock())),
            )
            event_operation = "budget:" + hashlib.sha256(
                f"{scope_type}\0{scope_id}".encode("utf-8")
            ).hexdigest()
            self._event(connection, event_operation, "budget_updated", {
                "scope_type": scope_type,
                "scope_id": scope_id,
                "input_limit": input_tokens,
                "output_limit": output_tokens,
                "total_limit": total_tokens,
            }, int(self.clock()))
            connection.commit()

    def clear_budget(self, scope_type: str, scope_id: str) -> bool:
        self._scope(scope_type, scope_id)
        now = int(self.clock())
        with connect(self.database_path) as connection:
            connection.execute("BEGIN IMMEDIATE")
            removed = connection.execute(
                "DELETE FROM token_budgets WHERE scope_type=? AND scope_id=?",
                (scope_type, scope_id),
            ).rowcount
            if removed:
                operation_id = "budget:" + hashlib.sha256(
                    f"{scope_type}\0{scope_id}".encode("utf-8")
                ).hexdigest()
                self._event(connection, operation_id, "budget_removed", {
                    "scope_type": scope_type, "scope_id": scope_id,
                }, now)
            connection.commit()
            return bool(removed)

    def reserve(
        self,
        operation_id: str,
        *,
        task_id: str | None,
        agent_id: str | None,
        model_id: str | None,
        input_tokens: int,
        output_tokens: int,
    ) -> BudgetDecision:
        self._identifier(operation_id)
        self._identities(task_id, agent_id, model_id)
        self._limits(input_tokens, output_tokens)
        if task_id is None and agent_id is None and model_id is None:
            raise AccountingError("missing_budget_scope")
        now = int(self.clock())
        with connect(self.database_path) as connection:
            connection.execute("BEGIN IMMEDIATE")
            if connection.execute(
                "SELECT 1 FROM token_reservations WHERE operation_id=? UNION ALL "
                "SELECT 1 FROM token_usage WHERE operation_id=? LIMIT 1",
                (operation_id, operation_id),
            ).fetchone():
                raise AccountingError("operation_already_accounted")
            code, checked_scopes = self._check_limits(
                connection, task_id, agent_id, model_id, input_tokens, output_tokens
            )
            if code:
                self._event(connection, operation_id, "budget_denied", {
                    "code": code, "input_tokens": input_tokens, "output_tokens": output_tokens,
                    "scopes": checked_scopes,
                }, now)
                connection.commit()
                return BudgetDecision(False, code, operation_id)
            connection.execute(
                """INSERT INTO token_reservations
                   (operation_id, task_id, agent_id, model_id, input_tokens, output_tokens, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (operation_id, task_id, agent_id, model_id, input_tokens, output_tokens, now),
            )
            self._event(connection, operation_id, "reserved", {
                "input_tokens": input_tokens, "output_tokens": output_tokens,
                "code": "reserved", "scopes": checked_scopes,
            }, now)
            connection.commit()
            return BudgetDecision(True, "reserved", operation_id)

    def record_usage(
        self,
        operation_id: str,
        *,
        input_tokens: int,
        output_tokens: int,
        provenance: str,
        task_id: str | None = None,
        agent_id: str | None = None,
        model_id: str | None = None,
        provider_id: str | None = None,
    ) -> None:
        self._identifier(operation_id)
        self._limits(input_tokens, output_tokens)
        self._identities(task_id, agent_id, model_id)
        if provenance not in {"reported", "estimated"}:
            raise AccountingError("invalid_usage_provenance")
        if provider_id is not None:
            self._identifier(provider_id)
        now = int(self.clock())
        with connect(self.database_path) as connection:
            connection.execute("BEGIN IMMEDIATE")
            current = connection.execute(
                "SELECT * FROM token_usage WHERE operation_id=?", (operation_id,)
            ).fetchone()
            reservation = connection.execute(
                "SELECT * FROM token_reservations WHERE operation_id=?", (operation_id,)
            ).fetchone()
            if (
                task_id is None and agent_id is None and model_id is None
                and current is None and reservation is None
            ):
                raise AccountingError("missing_usage_scope")
            if current is None:
                if reservation is None:
                    usage_task_id, usage_agent_id, usage_model_id = task_id, agent_id, model_id
                    event_type = "usage_recorded_unreserved"
                else:
                    usage_task_id, usage_agent_id, usage_model_id = (
                        reservation["task_id"], reservation["agent_id"], reservation["model_id"]
                    )
                    if any(provided is not None and provided != reserved for provided, reserved in zip(
                        (task_id, agent_id, model_id),
                        (usage_task_id, usage_agent_id, usage_model_id),
                    )):
                        raise AccountingError("usage_scope_mismatch")
                    event_type = "usage_recorded"
                connection.execute(
                    """INSERT INTO token_usage
                       (operation_id, task_id, agent_id, model_id, provider_id, input_tokens,
                        output_tokens, provenance, created_at, updated_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (operation_id, usage_task_id, usage_agent_id, usage_model_id, provider_id, input_tokens,
                     output_tokens, provenance, now, now),
                )
            elif current["provenance"] == "estimated" and provenance in {"estimated", "reported"}:
                if any(provided is not None and provided != current[column] for provided, column in zip(
                    (task_id, agent_id, model_id), ("task_id", "agent_id", "model_id")
                )):
                    raise AccountingError("usage_scope_mismatch")
                connection.execute(
                    """UPDATE token_usage SET input_tokens=?, output_tokens=?, provenance=?,
                       provider_id=COALESCE(?, provider_id), updated_at=? WHERE operation_id=?""",
                    (input_tokens, output_tokens, provenance, provider_id, now, operation_id),
                )
                event_type = "estimate_replaced" if provenance == "reported" else "estimate_updated"
            else:
                raise AccountingError("usage_already_final")
            if reservation is not None:
                connection.execute("DELETE FROM token_reservations WHERE operation_id=?", (operation_id,))
            self._event(connection, operation_id, event_type, {
                "input_tokens": input_tokens, "output_tokens": output_tokens,
                "provenance": provenance,
            }, now)
            stored = connection.execute(
                "SELECT * FROM token_usage WHERE operation_id=?", (operation_id,)
            ).fetchone()
            for scope_type, scope_id in self._identities(
                stored["task_id"], stored["agent_id"], stored["model_id"]
            ):
                budget = connection.execute(
                    "SELECT * FROM token_budgets WHERE scope_type=? AND scope_id=?",
                    (scope_type, scope_id),
                ).fetchone()
                overrun = self._overrun(connection, scope_type, scope_id, budget) if budget else None
                if overrun:
                    self._event(connection, operation_id, "budget_overrun", {
                        "scope_type": scope_type, "scope_id": scope_id, **overrun,
                    }, now)
            connection.commit()

    def cancel_reservation(self, operation_id: str) -> bool:
        self._identifier(operation_id)
        now = int(self.clock())
        with connect(self.database_path) as connection:
            connection.execute("BEGIN IMMEDIATE")
            removed = connection.execute(
                "DELETE FROM token_reservations WHERE operation_id=?", (operation_id,)
            ).rowcount
            if removed:
                self._event(connection, operation_id, "reservation_cancelled", {}, now)
            connection.commit()
            return bool(removed)

    def observe_context(
        self, task_id: str, prompt: str, *, agent_id: str | None = None, context: Iterable[str] = ()
    ) -> ContextObservation:
        self._identifier(task_id)
        if agent_id is not None:
            self._identifier(agent_id)
        fingerprint = context_fingerprint(prompt, context)
        now = int(self.clock())
        with connect(self.database_path) as connection:
            row = connection.execute(
                "SELECT seen_count FROM context_fingerprints WHERE task_id=? AND agent_id=? AND fingerprint=?",
                (task_id, agent_id or "", fingerprint),
            ).fetchone()
            count = 1 if row is None else int(row["seen_count"]) + 1
            connection.execute(
                """INSERT INTO context_fingerprints(task_id, agent_id, fingerprint, seen_count, first_seen, last_seen)
                   VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(task_id, agent_id, fingerprint)
                   DO UPDATE SET seen_count=excluded.seen_count, last_seen=excluded.last_seen""",
                (task_id, agent_id or "", fingerprint, count, now, now),
            )
            connection.commit()
        return ContextObservation(fingerprint, count > 1, count)

    def usage_summary(self, scope_type: str, scope_id: str) -> dict[str, int]:
        self._scope(scope_type, scope_id)
        field = _SCOPES[scope_type]
        with connect(self.database_path) as connection:
            rows = connection.execute(
                f"""SELECT provenance, COALESCE(SUM(input_tokens),0) AS input_tokens,
                    COALESCE(SUM(output_tokens),0) AS output_tokens, COUNT(*) AS operations
                    FROM token_usage WHERE {field}=? GROUP BY provenance""",
                (scope_id,),
            ).fetchall()
        result = {
            "reported_input_tokens": 0, "reported_output_tokens": 0, "reported_operations": 0,
            "estimated_input_tokens": 0, "estimated_output_tokens": 0, "estimated_operations": 0,
        }
        for row in rows:
            prefix = row["provenance"]
            result[f"{prefix}_input_tokens"] = int(row["input_tokens"])
            result[f"{prefix}_output_tokens"] = int(row["output_tokens"])
            result[f"{prefix}_operations"] = int(row["operations"])
        return result

    @staticmethod
    def _check_limits(
        connection: sqlite3.Connection,
        task_id: str | None,
        agent_id: str | None,
        model_id: str | None,
        input_tokens: int,
        output_tokens: int,
    ) -> tuple[str | None, list[dict[str, object]]]:
        checked: list[dict[str, object]] = []
        failure: str | None = None
        for scope_type, scope_id in TokenAccountingService._identities(task_id, agent_id, model_id):
            budget = connection.execute(
                "SELECT * FROM token_budgets WHERE scope_type=? AND scope_id=?",
                (scope_type, scope_id),
            ).fetchone()
            if budget is None:
                continue
            field = _SCOPES[scope_type]
            used = connection.execute(
                f"SELECT COALESCE(SUM(input_tokens),0), COALESCE(SUM(output_tokens),0) FROM token_usage WHERE {field}=?",
                (scope_id,),
            ).fetchone()
            reserved = connection.execute(
                f"SELECT COALESCE(SUM(input_tokens),0), COALESCE(SUM(output_tokens),0) FROM token_reservations WHERE {field}=?",
                (scope_id,),
            ).fetchone()
            projected_input = int(used[0]) + int(reserved[0]) + input_tokens
            projected_output = int(used[1]) + int(reserved[1]) + output_tokens
            details: dict[str, object] = {
                "scope_type": scope_type,
                "scope_id": scope_id,
                "used_input": int(used[0]),
                "used_output": int(used[1]),
                "reserved_input": int(reserved[0]),
                "reserved_output": int(reserved[1]),
                "projected_input": projected_input,
                "projected_output": projected_output,
                "input_limit": budget["input_limit"],
                "output_limit": budget["output_limit"],
                "total_limit": budget["total_limit"],
            }
            checked.append(details)
            if budget["input_limit"] is not None and projected_input > budget["input_limit"]:
                failure = failure or "input_budget_exceeded"
            elif budget["output_limit"] is not None and projected_output > budget["output_limit"]:
                failure = failure or "output_budget_exceeded"
            elif budget["total_limit"] is not None and projected_input + projected_output > budget["total_limit"]:
                failure = failure or "total_budget_exceeded"
        return failure, checked

    @staticmethod
    def _overrun(
        connection: sqlite3.Connection, scope_type: str, scope_id: str, budget: sqlite3.Row
    ) -> dict[str, object] | None:
        field = _SCOPES[scope_type]
        totals = connection.execute(
            f"SELECT COALESCE(SUM(input_tokens),0), COALESCE(SUM(output_tokens),0) FROM token_usage WHERE {field}=?",
            (scope_id,),
        ).fetchone()
        input_tokens, output_tokens = int(totals[0]), int(totals[1])
        over = (
            (budget["input_limit"] is not None and input_tokens > budget["input_limit"])
            or (budget["output_limit"] is not None and output_tokens > budget["output_limit"])
            or (budget["total_limit"] is not None and input_tokens + output_tokens > budget["total_limit"])
        )
        return {
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "input_limit": budget["input_limit"],
            "output_limit": budget["output_limit"],
            "total_limit": budget["total_limit"],
        } if over else None

    @staticmethod
    def _event(connection: sqlite3.Connection, operation_id: str, event_type: str,
               details: dict[str, object], now: int) -> None:
        connection.execute(
            "INSERT INTO token_usage_events(operation_id, event_type, details_json, occurred_at) VALUES (?, ?, ?, ?)",
            (operation_id, event_type, json.dumps(details, sort_keys=True, separators=(",", ":")), now),
        )

    @staticmethod
    def _scope(scope_type: str, scope_id: str) -> None:
        if scope_type not in _SCOPES:
            raise AccountingError("invalid_budget_scope")
        TokenAccountingService._identifier(scope_id)

    @staticmethod
    def _identities(task_id: str | None, agent_id: str | None, model_id: str | None) -> list[tuple[str, str]]:
        result = []
        for scope_type, scope_id in (("task", task_id), ("agent", agent_id), ("model", model_id)):
            if scope_id is not None:
                TokenAccountingService._scope(scope_type, scope_id)
                result.append((scope_type, scope_id))
        return result

    @staticmethod
    def _identifier(value: str) -> None:
        if not isinstance(value, str) or not _ID.fullmatch(value):
            raise AccountingError("invalid_identifier")

    @staticmethod
    def _limits(*values: int | None) -> None:
        for value in values:
            if value is not None and (
                not isinstance(value, int) or isinstance(value, bool) or not 0 <= value <= _MAX_TOKENS
            ):
                raise AccountingError("invalid_token_count")
