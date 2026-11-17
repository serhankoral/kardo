from __future__ import annotations

import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from kardo_backend.app import create_app
from kardo_backend.config import Settings
from kardo_backend.database import connect, migrate
from kardo_backend.experiences import ExperienceService
from kardo_backend.memory import MemoryService
from kardo_backend.memory_maintenance import MaintenanceError, MemoryMaintenanceService


class MemoryMaintenanceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.database = Path(self.temporary.name) / "maintenance.sqlite3"
        migrate(self.database)
        self.now = [1_800_000_000]
        self.service = MemoryMaintenanceService(self.database, clock=lambda: self.now[0])

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def test_daily_deduplication_is_a_report_and_approved_archive_preserves_source(self) -> None:
        memories = MemoryService(self.database, clock=lambda: self.now[0])
        first = memories.save(scope_type="project", scope_id="alpha", content="same text",
                              provenance="user", consent=True)
        second = memories.save(scope_type="project", scope_id="alpha", content=" same   text ",
                               provenance="user", consent=True)
        report = self.service.run("daily")
        self.assertEqual(report["summary"]["mode"], "dry_run")
        proposal = report["summary"]["archive_proposals"][0]
        self.assertIn(proposal["source_id"], {first["memory_id"], second["memory_id"]})
        self.assertNotEqual(proposal["source_id"], report["summary"]["duplicate_groups"][0]["keep_id"])
        with self.assertRaisesRegex(MaintenanceError, "maintenance_archive_approval_required"):
            self.service.approve_archive(report["report_id"], proposal["proposal_id"], approved=False)
        result = self.service.approve_archive(report["report_id"], proposal["proposal_id"], approved=True)
        self.assertTrue(result["source_preserved"])
        with connect(self.database) as connection:
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM memory_items").fetchone()[0], 2)
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM maintenance_archive").fetchone()[0], 1)

    def test_weekly_reports_conflicts_and_stale_without_mutating_experiences(self) -> None:
        experiences = ExperienceService(self.database, clock=lambda: self.now[0])
        experiences.record(project_id="alpha", topic="same topic", summary="old failure", outcome="failure",
                           evidence_kind="test", evidence_ref="test-1", provenance="ci")
        experiences.record(project_id="alpha", topic="same topic", summary="new success", outcome="success",
                           evidence_kind="test", evidence_ref="test-2", provenance="ci")
        report = self.service.run("weekly")
        self.assertEqual(len(report["summary"]["conflicts"]), 2)
        self.assertEqual(len(report["summary"]["stale_experiences"]), 1)
        self.assertTrue(report["summary"]["archive_proposals"])

    def test_monthly_integrity_check_and_due_scheduler(self) -> None:
        report = self.service.run("monthly")
        self.assertEqual(report["summary"]["integrity_check"], ["ok"])
        with connect(self.database) as connection:
            connection.execute("UPDATE maintenance_schedules SET next_run=? WHERE schedule_name='daily'", (self.now[0],))
            connection.commit()
        due = self.service.run_due()
        self.assertEqual(len(due), 1)
        self.assertEqual(due[0]["schedule_name"], "daily")
        self.assertEqual(self.service.run_due(), [])

    def test_failed_and_interrupted_runs_can_be_retried(self) -> None:
        with patch.object(self.service, "_report", side_effect=RuntimeError("fixture")):
            with self.assertRaisesRegex(MaintenanceError, "maintenance_run_failed"):
                self.service.run("daily")
        failed = self.service.reports(limit=1)[0]
        self.assertEqual(failed["status"], "failed")
        retried = self.service.retry(failed["report_id"])
        self.assertEqual(retried["status"], "completed")

        with connect(self.database) as connection:
            connection.execute(
                "INSERT INTO maintenance_reports(report_id,schedule_name,status,summary_json,started_at) VALUES('interrupted-id','weekly','running','{}',?)",
                (self.now[0],),
            )
            connection.commit()
        self.service.interrupt("interrupted-id")
        self.assertEqual(self.service.retry("interrupted-id")["status"], "completed")

    def test_scheduler_can_be_disabled_and_no_archive_without_approval(self) -> None:
        self.service.set_enabled("daily", False)
        self.assertEqual(next(item for item in self.service.schedules() if item["schedule_name"] == "daily")["enabled"], 0)
        with self.assertRaisesRegex(MaintenanceError, "maintenance_archive_approval_required"):
            self.service.approve_archive("missing-report", "x", approved=False)


class MemoryMaintenanceApiTests(unittest.TestCase):
    def test_authenticated_scheduler_and_report_routes(self) -> None:
        asyncio.run(self._exercise_api())

    async def _exercise_api(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            token = "maintenance-api-token"
            app = create_app(Settings(database_path=Path(temporary) / "api.sqlite3", api_token=token))
            async with app.router.lifespan_context(app):
                transport = httpx.ASGITransport(app=app)
                async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1") as client:
                    self.assertEqual((await client.get("/api/maintenance/schedules")).status_code, 401)
                    headers = {"Authorization": f"Bearer {token}"}
                    schedules = await client.get("/api/maintenance/schedules", headers=headers)
                    self.assertEqual(len(schedules.json()["schedules"]), 3)
                    report = await client.post("/api/maintenance/run/daily", headers=headers)
                    self.assertEqual(report.json()["status"], "completed")
                    listed = await client.get("/api/maintenance/reports?limit=1", headers=headers)
                    self.assertEqual(listed.json()["reports"][0]["report_id"], report.json()["report_id"])


if __name__ == "__main__":
    unittest.main()
