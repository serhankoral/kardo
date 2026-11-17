from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import time
import uuid
from pathlib import Path

from .database import connect


class MaintenanceError(RuntimeError):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class MemoryMaintenanceService:
    INTERVALS = {"daily": 86_400, "weekly": 604_800, "monthly": 2_592_000}

    def __init__(self, database_path: Path, *, clock=time.time) -> None:
        self.database_path = database_path
        self.clock = clock
        self.ensure_schedules()

    def ensure_schedules(self) -> None:
        now = int(self.clock())
        with connect(self.database_path) as connection:
            for name, interval in self.INTERVALS.items():
                connection.execute(
                    """INSERT OR IGNORE INTO maintenance_schedules
                       (schedule_name, enabled, interval_seconds, next_run)
                       VALUES (?, 1, ?, ?)""", (name, interval, now + interval),
                )
            connection.execute(
                "UPDATE maintenance_reports SET status='interrupted',error_code='scheduler_restarted',completed_at=? WHERE status='running'",
                (now,),
            )
            connection.commit()

    def schedules(self) -> list[dict[str, object]]:
        with connect(self.database_path) as connection:
            return [dict(row) for row in connection.execute(
                "SELECT * FROM maintenance_schedules ORDER BY schedule_name"
            ).fetchall()]

    def reports(self, *, limit: int = 50) -> list[dict[str, object]]:
        if not isinstance(limit, int) or not 1 <= limit <= 200:
            raise MaintenanceError("maintenance_limit_invalid")
        with connect(self.database_path) as connection:
            ids = [row[0] for row in connection.execute(
                "SELECT report_id FROM maintenance_reports ORDER BY started_at DESC LIMIT ?", (limit,)
            ).fetchall()]
        return [self.get_report(report_id) for report_id in ids]

    def set_enabled(self, name: str, enabled: bool) -> None:
        if name not in self.INTERVALS or not isinstance(enabled, bool):
            raise MaintenanceError("maintenance_schedule_invalid")
        with connect(self.database_path) as connection:
            cursor = connection.execute(
                "UPDATE maintenance_schedules SET enabled=?,next_run=? WHERE schedule_name=?",
                (int(enabled), int(self.clock()) + self.INTERVALS[name], name),
            )
            if cursor.rowcount != 1:
                raise MaintenanceError("maintenance_schedule_not_found")
            connection.commit()

    def run_due(self) -> list[dict[str, object]]:
        now = int(self.clock())
        with connect(self.database_path) as connection:
            due = connection.execute(
                "SELECT schedule_name,interval_seconds FROM maintenance_schedules WHERE enabled=1 AND next_run<=?",
                (now,),
            ).fetchall()
            claimed = []
            for row in due:
                cursor = connection.execute(
                    "UPDATE maintenance_schedules SET next_run=? WHERE schedule_name=? AND enabled=1 AND next_run<=?",
                    (now + row["interval_seconds"], row["schedule_name"], now),
                )
                if cursor.rowcount == 1:
                    claimed.append(row["schedule_name"])
            connection.commit()
        results = []
        for name in claimed:
            try:
                results.append(self.run(name))
            except MaintenanceError:
                with connect(self.database_path) as connection:
                    report = connection.execute(
                        "SELECT report_id FROM maintenance_reports WHERE schedule_name=? ORDER BY started_at DESC LIMIT 1",
                        (name,),
                    ).fetchone()
                if report:
                    results.append(self.get_report(report["report_id"]))
        return results

    def run(self, name: str) -> dict[str, object]:
        if name not in self.INTERVALS:
            raise MaintenanceError("maintenance_schedule_invalid")
        report_id = str(uuid.uuid4())
        started = int(self.clock())
        with connect(self.database_path) as connection:
            connection.execute(
                "INSERT INTO maintenance_reports(report_id,schedule_name,status,summary_json,started_at) VALUES(?,?, 'running','{}',?)",
                (report_id, name, started),
            )
            connection.commit()
        try:
            summary = self._report(name)
            completed = int(self.clock())
            with connect(self.database_path) as connection:
                connection.execute(
                    "UPDATE maintenance_reports SET status='completed',summary_json=?,completed_at=? WHERE report_id=?",
                    (json.dumps(summary, ensure_ascii=False, separators=(",", ":")), completed, report_id),
                )
                connection.execute(
                    "UPDATE maintenance_schedules SET last_run=?,next_run=? WHERE schedule_name=?",
                    (completed, completed + self.INTERVALS[name], name),
                )
                connection.commit()
        except Exception as exc:
            with connect(self.database_path) as connection:
                connection.execute(
                    "UPDATE maintenance_reports SET status='failed',error_code='maintenance_run_failed',completed_at=? WHERE report_id=?",
                    (int(self.clock()), report_id),
                )
                connection.commit()
            raise MaintenanceError("maintenance_run_failed") from exc
        return self.get_report(report_id)

    def interrupt(self, report_id: str) -> None:
        with connect(self.database_path) as connection:
            cursor = connection.execute(
                "UPDATE maintenance_reports SET status='interrupted',completed_at=? WHERE report_id=? AND status='running'",
                (int(self.clock()), report_id),
            )
            if cursor.rowcount != 1:
                raise MaintenanceError("maintenance_report_not_running")
            connection.commit()

    def retry(self, report_id: str) -> dict[str, object]:
        with connect(self.database_path) as connection:
            row = connection.execute(
                "SELECT schedule_name,status FROM maintenance_reports WHERE report_id=?", (report_id,)
            ).fetchone()
            if row is None:
                raise MaintenanceError("maintenance_report_not_found")
            if row["status"] not in {"failed", "interrupted"}:
                raise MaintenanceError("maintenance_report_not_retryable")
        return self.run(row["schedule_name"])

    def approve_archive(self, report_id: str, proposal_id: str, *, approved: bool) -> dict[str, object]:
        if approved is not True:
            raise MaintenanceError("maintenance_archive_approval_required")
        report = self.get_report(report_id)
        if report["status"] != "completed":
            raise MaintenanceError("maintenance_report_not_complete")
        proposals = report["summary"].get("archive_proposals", [])
        proposal = next((item for item in proposals if item.get("proposal_id") == proposal_id), None)
        if proposal is None:
            raise MaintenanceError("maintenance_archive_proposal_not_found")
        table = proposal["source_table"]
        if table not in {"memory_items", "experience_items"}:
            raise MaintenanceError("maintenance_archive_proposal_invalid")
        key = "memory_id" if table == "memory_items" else "experience_id"
        with connect(self.database_path) as connection:
            row = connection.execute(f"SELECT * FROM {table} WHERE {key}=?", (proposal["source_id"],)).fetchone()
            if row is None:
                raise MaintenanceError("maintenance_archive_source_not_found")
            connection.execute(
                """INSERT INTO maintenance_archive(report_id,proposal_id,source_table,source_id,record_json,approval_at)
                   VALUES(?,?,?,?,?,?)""",
                (report_id, proposal_id, table, proposal["source_id"],
                 json.dumps(dict(row), ensure_ascii=False, separators=(",", ":")), int(self.clock())),
            )
            connection.commit()
        return {"archived_copy": True, "source_preserved": True, "proposal_id": proposal_id}

    def get_report(self, report_id: str) -> dict[str, object]:
        with connect(self.database_path) as connection:
            row = connection.execute("SELECT * FROM maintenance_reports WHERE report_id=?", (report_id,)).fetchone()
        if row is None:
            raise MaintenanceError("maintenance_report_not_found")
        result = dict(row)
        try:
            result["summary"] = json.loads(result.pop("summary_json"))
        except json.JSONDecodeError as exc:
            raise MaintenanceError("maintenance_report_corrupt") from exc
        return result

    def _report(self, name: str) -> dict[str, object]:
        if name == "daily":
            return self._daily_report()
        if name == "weekly":
            return self._weekly_report()
        return self._monthly_report()

    def _daily_report(self) -> dict[str, object]:
        with connect(self.database_path) as connection:
            rows = connection.execute("SELECT memory_id,scope_type,scope_id,content,provenance,created_at FROM memory_items ORDER BY created_at DESC").fetchall()
        groups: dict[str, list[sqlite3.Row]] = {}
        corrupt = []
        for row in rows:
            normalized = re.sub(r"\s+", " ", str(row["content"])).strip().casefold()
            scoped_text = f"{row['scope_type']}\0{row['scope_id']}\0{normalized}"
            fingerprint = hashlib.sha256(scoped_text.encode()).hexdigest()
            groups.setdefault(fingerprint, []).append(row)
            if not normalized or len(normalized) > 4000 or not str(row["provenance"]).strip():
                corrupt.append(row["memory_id"])
        duplicate_groups = []
        proposals = []
        for fingerprint, items in groups.items():
            if len(items) < 2:
                continue
            keep = items[0]
            duplicate_ids = [row["memory_id"] for row in items[1:]]
            duplicate_groups.append({"fingerprint": fingerprint, "scope_type": keep["scope_type"],
                                     "scope_id": keep["scope_id"], "keep_id": keep["memory_id"],
                                     "duplicate_ids": duplicate_ids})
            proposals.extend(self._proposal("memory_items", item_id) for item_id in duplicate_ids)
        return {"mode": "dry_run", "duplicate_groups": duplicate_groups,
                "corrupt_memory_ids": corrupt, "archive_proposals": proposals}

    def _weekly_report(self) -> dict[str, object]:
        with connect(self.database_path) as connection:
            rows = connection.execute(
                "SELECT experience_id,project_id,topic,outcome,confidence,stale,conflicted FROM experience_items "
                "WHERE stale=1 OR conflicted=1"
            ).fetchall()
        conflicts = [dict(row) for row in rows if row["conflicted"]]
        stale = [dict(row) for row in rows if row["stale"]]
        return {"mode": "dry_run", "conflicts": conflicts, "stale_experiences": stale,
                "archive_proposals": [self._proposal("experience_items", row["experience_id"]) for row in rows]}

    def _monthly_report(self) -> dict[str, object]:
        with connect(self.database_path) as connection:
            integrity = [row[0] for row in connection.execute("PRAGMA integrity_check").fetchall()]
            rows = connection.execute(
                "SELECT experience_id FROM experience_items WHERE stale=1 OR conflicted=1"
            ).fetchall()
        return {"mode": "dry_run", "integrity_check": integrity,
                "archive_proposals": [self._proposal("experience_items", row["experience_id"]) for row in rows]}

    @staticmethod
    def _proposal(source_table: str, source_id: str) -> dict[str, str]:
        proposal_id = f"{source_table}:{source_id}"
        return {"proposal_id": proposal_id, "source_table": source_table, "source_id": source_id}
