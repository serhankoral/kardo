from __future__ import annotations

import asyncio
import tempfile
import unittest
from pathlib import Path

import httpx

from kardo_backend.app import create_app
from kardo_backend.config import Settings
from kardo_backend.database import migrate
from kardo_backend.experiences import ExperienceError, ExperienceService


class ExperienceServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.database = Path(self.temporary.name) / "experiences.sqlite3"
        migrate(self.database)
        self.service = ExperienceService(self.database, clock=lambda: 1_800_000_000)

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def record(self, project: str, outcome: str = "success", evidence: str | None = "run-001",
               topic: str = "SQLite WAL migration"):
        return self.service.record(
            project_id=project, topic=topic, summary=f"{outcome} evidence says migrate safely",
            outcome=outcome, evidence_kind="test" if evidence else None,
            evidence_ref=evidence, provenance="ci-run-42",
        )

    def test_confidence_progression_requires_distinct_project_evidence(self) -> None:
        unverified = self.service.record(
            project_id="alpha", topic="WAL migration", summary="Migration approach",
            outcome="success", evidence_kind=None, evidence_ref=None, provenance="note",
        )
        self.assertEqual(unverified["confidence"], "unverified")
        self.record("alpha")
        with self.assertRaisesRegex(ExperienceError, "experience_cross_project_evidence_required"):
            self.service.promote("SQLite WAL migration")
        self.record("beta", evidence="run-002")
        self.assertEqual(self.service.promote("SQLite WAL migration"), 2)
        self.assertEqual(self.service.get(self.service.search(
            "SQLite WAL migration", project_id="alpha", include_shared=True
        )[0]["experience_id"])["confidence"], "successful_across_projects")
        self.assertEqual(self.service.promote("SQLite WAL migration", standard_approved=True), 2)
        standard = next(item for item in self.service.search("SQLite WAL migration", project_id="alpha", include_shared=True)
                        if item["topic"] == "sqlite wal migration")
        self.assertEqual(standard["confidence"], "standard")

    def test_cross_project_isolation_and_failures_remain_visible(self) -> None:
        failed = self.record("alpha", outcome="failure", evidence="failed-test", topic="database restore")
        self.record("alpha", outcome="success", evidence="alpha-passed")
        self.record("beta", outcome="success", evidence="passed-test")
        self.service.promote("SQLite WAL migration")
        local = self.service.search("database restore", project_id="alpha")
        self.assertEqual([item["experience_id"] for item in local], [failed["experience_id"]])
        self.assertEqual(local[0]["outcome"], "failure")
        shared = self.service.search("SQLite WAL", project_id="gamma", include_shared=True)
        self.assertEqual({item["project_id"] for item in shared}, {"alpha", "beta"})
        self.assertTrue(all(item["outcome"] == "success" for item in shared))

    def test_contradictory_updates_are_retained_stale_and_conflicted(self) -> None:
        old = self.record("alpha", outcome="failure", evidence="failure-case")
        new = self.record("alpha", outcome="success", evidence="success-case")
        self.assertTrue(self.service.get(old["experience_id"])["stale"])
        items = self.service.search("SQLite WAL", project_id="alpha")
        self.assertEqual({item["outcome"] for item in items}, {"success", "failure"})
        self.assertTrue(all(item["conflicted"] for item in items))
        self.assertEqual(new["provenance"], "ci-run-42")
        with self.assertRaisesRegex(ExperienceError, "experience_cross_project_evidence_required"):
            self.service.promote("SQLite WAL migration")


class ExperienceApiTests(unittest.TestCase):
    def test_authenticated_record_search_and_promotion(self) -> None:
        asyncio.run(self._exercise_api())

    async def _exercise_api(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            token = "experience-api-test-token"
            app = create_app(Settings(database_path=Path(temporary) / "api.sqlite3", api_token=token))
            async with app.router.lifespan_context(app):
                transport = httpx.ASGITransport(app=app)
                async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1") as client:
                    headers = {"Authorization": f"Bearer {token}"}
                    body = {"project_id": "a", "topic": "stable runner", "summary": "Runner passed",
                            "outcome": "success", "evidence_kind": "test", "evidence_ref": "ci-1",
                            "provenance": "ci"}
                    self.assertEqual((await client.post("/api/experiences", headers=headers, json=body)).status_code, 200)
                    body["project_id"] = "b"
                    body["evidence_ref"] = "ci-2"
                    await client.post("/api/experiences", headers=headers, json=body)
                    promoted = await client.post("/api/experiences/promote", headers=headers,
                        json={"topic": "stable runner", "standard_approved": False})
                    searched = await client.post("/api/experiences/search", headers=headers,
                        json={"query": "runner", "project_id": "other", "include_shared": True})
            self.assertEqual(promoted.json()["confidence"], "successful_across_projects")
            self.assertEqual(len(searched.json()["items"]), 2)


if __name__ == "__main__":
    unittest.main()
