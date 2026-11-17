from __future__ import annotations

import asyncio
import tempfile
import unittest
from pathlib import Path

import httpx

from kardo_backend.app import create_app
from kardo_backend.config import Settings
from kardo_backend.database import connect, migrate
from kardo_backend.orchestration import (
    OrchestrationError,
    OrchestrationService,
    PlanValidationError,
    validate_planner_output,
)
from kardo_backend.security import (
    ActionRequest,
    ActorKind,
    AuthorizationService,
    Capability,
    Principal,
    SecurityError,
)
from kardo_backend.tasks import TaskService


def valid_plan() -> dict[str, object]:
    return {
        "title": "Implement a bounded feature",
        "summary": "Inspect first, then make and verify a small change.",
        "steps": [
            {"id": "inspect", "title": "Inspect", "description": "Review the relevant files.",
             "kind": "inspect", "depends_on": []},
            {"id": "test", "title": "Verify", "description": "Run the focused check.",
             "kind": "test", "depends_on": ["inspect"]},
        ],
    }


class PlanValidationTests(unittest.TestCase):
    def test_valid_plan_is_canonical_and_dependencies_are_validated(self) -> None:
        plan = valid_plan()
        plan["steps"][0]["title"] = "  Inspect  "
        result = validate_planner_output(plan)
        self.assertEqual(result.value["steps"][0]["title"], "Inspect")
        self.assertEqual(len(result.digest), 64)

    def test_permission_fields_unknown_fields_and_cycles_are_rejected(self) -> None:
        plan = valid_plan()
        plan["permissions"] = ["EXECUTE"]
        with self.assertRaisesRegex(PlanValidationError, "plan_schema_invalid"):
            validate_planner_output(plan)

        plan = valid_plan()
        plan["steps"][0]["command"] = "run arbitrary command"
        with self.assertRaisesRegex(PlanValidationError, "plan_step_schema_invalid"):
            validate_planner_output(plan)

        plan = valid_plan()
        plan["steps"][0]["depends_on"] = ["test"]
        with self.assertRaisesRegex(PlanValidationError, "plan_dependency_cycle"):
            validate_planner_output(plan)

    def test_dependency_must_resolve_inside_the_same_plan(self) -> None:
        plan = valid_plan()
        plan["steps"][1]["depends_on"] = ["missing"]
        with self.assertRaisesRegex(PlanValidationError, "plan_dependency_not_found"):
            validate_planner_output(plan)


class OrchestrationServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.database = Path(self.temporary.name) / "orchestration.sqlite3"
        migrate(self.database)
        self.now = [1_800_000_000]
        self.authorization = AuthorizationService(self.database, clock=lambda: self.now[0])
        self.tasks = TaskService(self.database, self.authorization, clock=lambda: self.now[0])
        self.orchestrator = OrchestrationService(
            self.database, self.authorization, clock=lambda: self.now[0]
        )
        self.resource = "project:orchestration-tests"
        self.desktop = Principal(ActorKind.DESKTOP, frozenset({self.resource}))
        self.model = Principal(ActorKind.MODEL, frozenset({self.resource}))
        self.user = Principal(ActorKind.USER, frozenset({self.resource}))
        self.backend = Principal(ActorKind.BACKEND, frozenset({self.resource}))
        self.task, _ = self.tasks.create(
            self.desktop,
            resource=self.resource,
            idempotency_key="orchestration-1",
            request={"title": "Test", "prompt": "Inspect and verify"},
        )

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def _start_with_plan(self) -> tuple[str, str]:
        task_id = self.task["task_id"]
        self.orchestrator.start(self.desktop, task_id)
        state = self.orchestrator.submit_plan(self.model, task_id, valid_plan())
        return state["plan"]["plan_id"], state["plan"]["digest"]

    def test_plan_approval_is_separate_from_execution_approval(self) -> None:
        task_id = self.task["task_id"]
        plan_id, digest = self._start_with_plan()
        plan_approval = self.authorization.issue_approval(
            self.user,
            ActionRequest(Capability.ADMIN, "plan.approve", self.resource,
                          target=plan_id, arguments=(digest,)),
        )
        with self.assertRaises(SecurityError):
            self.orchestrator.approve_plan(self.model, plan_id, plan_approval.token)
        ready = self.orchestrator.approve_plan(self.backend, plan_id, plan_approval.token)
        self.assertEqual(ready["state"], "ready")
        self.assertEqual(self.tasks.get(self.desktop, task_id)["status"], "queued")

        with connect(self.database) as connection:
            request_digest = connection.execute(
                "SELECT request_digest FROM tasks WHERE task_id=?", (task_id,)
            ).fetchone()[0]
        with self.assertRaises(SecurityError):
            self.tasks.claim(
                task_id, principal=self.backend, approval_token=plan_approval.token, lease_seconds=20
            )
        self.assertEqual(self.tasks.get(self.desktop, task_id)["status"], "queued")

        execution_approval = self.authorization.issue_approval(
            self.user,
            ActionRequest(Capability.EXECUTE, "task.execute", self.resource,
                          target=task_id, arguments=(request_digest,)),
        )
        claimed = self.tasks.claim(
            task_id, principal=self.backend, approval_token=execution_approval.token, lease_seconds=20
        )
        running = self.orchestrator.mark_execution_started(
            task_id, lease_token=claimed["lease_token"]
        )
        self.assertEqual(running["state"], "running")
        self.tasks.finish(task_id, lease_token=claimed["lease_token"], status="completed")
        finished = self.orchestrator.finish(task_id, lease_token=claimed["lease_token"])
        self.assertEqual(finished["state"], "completed")
        with connect(self.database) as connection:
            statuses = [row[0] for row in connection.execute(
                "SELECT event_type FROM orchestration_events WHERE task_id=? ORDER BY event_id",
                (task_id,),
            )]
        self.assertEqual(statuses, [
            "planning_started", "plan_validated", "plan_approved", "execution_started", "run_finished"
        ])

    def test_invalid_plan_is_blocked_without_persisting_untrusted_payload(self) -> None:
        task_id = self.task["task_id"]
        self.orchestrator.start(self.desktop, task_id)
        invalid = valid_plan()
        invalid["permissions"] = ["EXECUTE"]
        invalid["secret_command"] = "private command text"
        with self.assertRaisesRegex(PlanValidationError, "plan_schema_invalid"):
            self.orchestrator.submit_plan(self.model, task_id, invalid)
        blocked = self.orchestrator.get(task_id, principal=self.desktop)
        self.assertEqual(blocked["state"], "blocked")
        self.assertIsNone(blocked["plan"])
        with connect(self.database) as connection:
            events = connection.execute(
                "SELECT details_json FROM orchestration_events WHERE task_id=?", (task_id,)
            ).fetchall()
        self.assertNotIn("private command text", repr([row[0] for row in events]))

    def test_task_dependencies_gate_orchestration_start(self) -> None:
        prerequisite, _ = self.tasks.create(
            self.desktop, resource=self.resource, idempotency_key="prerequisite",
            request={"title": "Prerequisite", "prompt": "Complete me"},
        )
        dependent, _ = self.tasks.create(
            self.desktop, resource=self.resource, idempotency_key="dependent",
            request={"title": "Dependent", "prompt": "Wait"},
            dependencies=(prerequisite["task_id"],),
        )
        with self.assertRaisesRegex(OrchestrationError, "task_dependencies_incomplete"):
            self.orchestrator.start(self.desktop, dependent["task_id"])
        with connect(self.database) as connection:
            row = connection.execute(
                "SELECT 1 FROM orchestration_runs WHERE task_id=?", (dependent["task_id"],)
            ).fetchone()
        self.assertIsNone(row)

    def test_cancelled_task_remains_cancelled_in_orchestration_state(self) -> None:
        task_id = self.task["task_id"]
        plan_id, digest = self._start_with_plan()
        plan_approval = self.authorization.issue_approval(
            self.user,
            ActionRequest(Capability.ADMIN, "plan.approve", self.resource,
                          target=plan_id, arguments=(digest,)),
        )
        self.orchestrator.approve_plan(self.backend, plan_id, plan_approval.token)
        with connect(self.database) as connection:
            request_digest = connection.execute(
                "SELECT request_digest FROM tasks WHERE task_id=?", (task_id,)
            ).fetchone()[0]
        execution_approval = self.authorization.issue_approval(
            self.user,
            ActionRequest(Capability.EXECUTE, "task.execute", self.resource,
                          target=task_id, arguments=(request_digest,)),
        )
        claimed = self.tasks.claim(
            task_id, principal=self.backend, approval_token=execution_approval.token,
        )
        self.orchestrator.mark_execution_started(task_id, lease_token=claimed["lease_token"])
        self.tasks.finish(task_id, lease_token=claimed["lease_token"], status="cancelled")
        finished = self.orchestrator.finish(task_id, lease_token=claimed["lease_token"])
        self.assertEqual(finished["state"], "cancelled")
        self.assertEqual(finished["reason_code"], "task_cancelled")


class OrchestrationApiTests(unittest.TestCase):
    def test_authenticated_start_and_planner_contract(self) -> None:
        asyncio.run(self._exercise())

    async def _exercise(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            token = "orchestration-api-test-token"
            app = create_app(Settings(Path(temporary) / "api.sqlite3", token))
            async with app.router.lifespan_context(app):
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=app),
                    base_url="http://127.0.0.1:49174",
                    headers={"Authorization": f"Bearer {token}"},
                ) as client:
                    created = await client.post(
                        "/api/tasks", json={
                            "resource": "project:api-plan", "title": "Plan API", "prompt": "Propose a plan"
                        }, headers={"Idempotency-Key": "api-plan-1"},
                    )
                    self.assertEqual(created.status_code, 201)
                    task_id = created.json()["task"]["task_id"]
                    started = await client.post(f"/api/tasks/{task_id}/orchestration/start")
                    self.assertEqual(started.status_code, 200)
                    self.assertEqual(started.json()["state"], "planning")
                    proposed = await client.post(
                        f"/api/tasks/{task_id}/plans", json={"output": valid_plan()}
                    )
                    self.assertEqual(proposed.status_code, 200)
                    self.assertEqual(proposed.json()["state"], "awaiting_approval")
                    self.assertEqual(
                        (await client.get(f"/api/tasks/{task_id}/orchestration")).json()["plan"]["status"],
                        "validated",
                    )
                    self.assertEqual(
                        (await client.post(
                            f"/api/tasks/{task_id}/plans", json={"output": {"permissions": ["EXECUTE"]}}
                        )).status_code,
                        422,
                    )


if __name__ == "__main__":
    unittest.main()
