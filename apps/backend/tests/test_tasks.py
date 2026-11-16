from __future__ import annotations

import asyncio
import concurrent.futures
import tempfile
import threading
import unittest
from pathlib import Path

import httpx

from kardo_backend.app import create_app
from kardo_backend.config import Settings
from kardo_backend.database import connect, migrate
from kardo_backend.security import (
    ActionRequest,
    ActorKind,
    AuthorizationService,
    Capability,
    Principal,
)
from kardo_backend.tasks import TaskError, TaskService


class TaskServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.database = Path(self.temporary.name) / "tasks.sqlite3"
        migrate(self.database)
        self.now = [1_800_000_000]
        self.authorization = AuthorizationService(self.database, clock=lambda: self.now[0])
        self.service = TaskService(self.database, self.authorization, clock=lambda: self.now[0])
        self.resource = "project:task-tests"
        self.desktop = Principal(ActorKind.DESKTOP, frozenset({self.resource}))
        self.user = Principal(ActorKind.USER, frozenset({self.resource}))
        self.backend = Principal(ActorKind.BACKEND, frozenset({self.resource}))

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def create(self, key: str = "request-1", *, dependencies: tuple[str, ...] = ()) -> dict[str, object]:
        record, created = self.service.create(
            self.desktop,
            resource=self.resource,
            idempotency_key=key,
            request={"title": "Example task", "prompt": "Do the work"},
            dependencies=dependencies,
        )
        self.assertTrue(created)
        return record

    def approve_and_claim(self, task_id: str) -> dict[str, object]:
        with connect(self.database) as connection:
            task = connection.execute(
                "SELECT request_digest FROM tasks WHERE task_id = ?", (task_id,)
            ).fetchone()
        action = ActionRequest(
            Capability.EXECUTE,
            "task.execute",
            self.resource,
            target=task_id,
            arguments=(task["request_digest"],),
        )
        approval = self.authorization.issue_approval(self.user, action)
        return self.service.claim(
            task_id,
            principal=self.backend,
            approval_token=approval.token,
            lease_seconds=20,
        )

    def test_idempotency_persistence_and_conflicting_reuse(self) -> None:
        task = self.create()
        duplicate, created = self.service.create(
            self.desktop,
            resource=self.resource,
            idempotency_key="request-1",
            request={"prompt": "Do the work", "title": "Example task"},
        )
        self.assertFalse(created)
        self.assertEqual(task["task_id"], duplicate["task_id"])
        with self.assertRaisesRegex(TaskError, "idempotency_key_conflict"):
            self.service.create(
                self.desktop,
                resource=self.resource,
                idempotency_key="request-1",
                request={"title": "Different task"},
            )
        restarted = TaskService(self.database, self.authorization, clock=lambda: self.now[0])
        self.assertEqual(restarted.get(self.desktop, task["task_id"])["status"], "queued")

    def test_dependencies_gate_claim_and_events_commit_with_transitions(self) -> None:
        prerequisite = self.create("first")
        dependent = self.create("second", dependencies=(prerequisite["task_id"],))
        self.service.add_subtask(self.desktop, prerequisite["task_id"], "Inspect files")
        blocked_approval = self._approval_for(dependent["task_id"])
        with self.assertRaisesRegex(TaskError, "task_dependencies_incomplete"):
            self.service.claim(
                dependent["task_id"],
                principal=self.backend,
                approval_token=blocked_approval,
                lease_seconds=20,
            )
        claimed_first = self.approve_and_claim(prerequisite["task_id"])
        self.service.finish(
            prerequisite["task_id"],
            lease_token=claimed_first["lease_token"],
            status="completed",
            result={"ok": True},
        )
        claimed_second = self.service.claim(
            dependent["task_id"],
            principal=self.backend,
            approval_token=blocked_approval,
            lease_seconds=20,
        )
        self.service.finish(
            dependent["task_id"],
            lease_token=claimed_second["lease_token"],
            status="failed",
            error={"code": "fixture_failure"},
        )
        record = self.service.get(self.desktop, prerequisite["task_id"])
        self.assertEqual(record["status"], "completed")
        self.assertEqual(record["result"], {"ok": True})
        self.assertEqual(record["subtasks"][0]["title"], "Inspect files")
        self.assertEqual([event["sequence"] for event in record["events"]], [1, 2, 3, 4])

    def _approval_for(self, task_id: str) -> str:
        with connect(self.database) as connection:
            task = connection.execute(
                "SELECT request_digest FROM tasks WHERE task_id = ?", (task_id,)
            ).fetchone()
        approval = self.authorization.issue_approval(
            self.user,
            ActionRequest(
                Capability.EXECUTE,
                "task.execute",
                self.resource,
                target=task_id,
                arguments=(task["request_digest"],),
            ),
        )
        return approval.token

    def test_lease_recovery_resume_and_terminal_transition_rules(self) -> None:
        task = self.create()
        claim = self.approve_and_claim(task["task_id"])
        self.now[0] += 21
        self.assertEqual(self.service.recover_expired(), 1)
        interrupted = self.service.get(self.desktop, task["task_id"])
        self.assertEqual(interrupted["status"], "interrupted")
        resumed = self.service.resume(self.desktop, task["task_id"])
        self.assertEqual(resumed["status"], "queued")
        new_claim = self.approve_and_claim(task["task_id"])
        self.service.finish(
            task["task_id"], lease_token=new_claim["lease_token"], status="completed"
        )
        with self.assertRaisesRegex(TaskError, "task_not_resumable"):
            self.service.resume(self.desktop, task["task_id"])
        with self.assertRaisesRegex(TaskError, "task_lease_mismatch"):
            self.service.finish(
                task["task_id"], lease_token=claim["lease_token"], status="failed"
            )

    def test_claim_is_single_winner_under_concurrent_requests(self) -> None:
        task = self.create()
        tokens = [self._approval_for(task["task_id"]) for _ in range(2)]
        barrier = threading.Barrier(2)

        def claim(token: str):
            barrier.wait(timeout=3)
            try:
                return self.service.claim(
                    task["task_id"], principal=self.backend, approval_token=token, lease_seconds=20
                )
            except TaskError as error:
                return error.code

        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(claim, tokens))
        self.assertEqual(sum(isinstance(result, dict) for result in results), 1)
        self.assertEqual(sum(isinstance(result, str) for result in results), 1)
        self.assertEqual(self.service.get(self.desktop, task["task_id"])["status"], "running")

    def test_task_event_failure_rolls_back_task_creation(self) -> None:
        with connect(self.database) as connection:
            connection.execute(
                """CREATE TRIGGER reject_created_event BEFORE INSERT ON task_events
                   WHEN NEW.event_type = 'task_created'
                   BEGIN SELECT RAISE(ABORT, 'injected event failure'); END"""
            )
            connection.commit()
        with self.assertRaisesRegex(Exception, "injected event failure"):
            self.create()
        with connect(self.database) as connection:
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM tasks").fetchone()[0], 0)
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM task_events").fetchone()[0], 0)


class TaskApiTests(unittest.TestCase):
    def test_authenticated_task_api_supports_idempotency_and_resume(self) -> None:
        asyncio.run(self._exercise())

    async def _exercise(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            token = "task-api-test-token"
            app = create_app(Settings(Path(temporary) / "api.sqlite3", token))
            async with app.router.lifespan_context(app):
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=app),
                    base_url="http://127.0.0.1:49173",
                    headers={"Authorization": f"Bearer {token}"},
                ) as client:
                    body = {
                        "resource": "project:api-test",
                        "title": "API task",
                        "prompt": "Persist this task",
                    }
                    first = await client.post(
                        "/api/tasks", json=body, headers={"Idempotency-Key": "api-1"}
                    )
                    self.assertEqual(first.status_code, 201)
                    self.assertTrue(first.json()["created"])
                    duplicate = await client.post(
                        "/api/tasks", json=body, headers={"Idempotency-Key": "api-1"}
                    )
                    self.assertEqual(duplicate.status_code, 200)
                    self.assertFalse(duplicate.json()["created"])
                    task_id = first.json()["task"]["task_id"]
                    self.assertEqual((await client.get(f"/api/tasks/{task_id}")).status_code, 200)
                    cancel = await client.post(f"/api/tasks/{task_id}/cancel")
                    self.assertEqual(cancel.json()["status"], "cancelled")
                    self.assertEqual((await client.post(f"/api/tasks/{task_id}/resume")).status_code, 409)
                    self.assertEqual((await client.get("/api/tasks", params={"resource": "project:api-test"})).status_code, 200)

                    paused = await client.post(
                        "/api/tasks",
                        json=body,
                        headers={"Idempotency-Key": "api-2"},
                    )
                    paused_id = paused.json()["task"]["task_id"]
                    service = app.state.task_service
                    with connect(service.database_path) as connection:
                        task_row = connection.execute(
                            "SELECT request_digest FROM tasks WHERE task_id = ?", (paused_id,)
                        ).fetchone()
                    user = Principal(ActorKind.USER, frozenset({"project:api-test"}))
                    backend = Principal(ActorKind.BACKEND, frozenset({"project:api-test"}))
                    approval = service.authorization.issue_approval(
                        user,
                        ActionRequest(
                            Capability.EXECUTE,
                            "task.execute",
                            "project:api-test",
                            target=paused_id,
                            arguments=(task_row["request_digest"],),
                        ),
                    )
                    claimed = service.claim(
                        paused_id,
                        principal=backend,
                        approval_token=approval.token,
                    )
                    service.finish(
                        paused_id, lease_token=claimed["lease_token"], status="paused"
                    )
                    resumed = await client.post(f"/api/tasks/{paused_id}/resume")
                    self.assertEqual(resumed.status_code, 200)
                    self.assertEqual(resumed.json()["status"], "queued")


if __name__ == "__main__":
    unittest.main()
