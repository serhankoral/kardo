from __future__ import annotations

import asyncio
import os
import sys
import tempfile
import unittest
from pathlib import Path

from kardo_backend.agent_roles import AgentRole
from kardo_backend.codex_adapter import CodexAppServer, CodexProtocolError
from kardo_backend.codex_runtime import is_executor_refusal
from kardo_backend.database import connect, migrate
from kardo_backend.security import ActionRequest, ActorKind, AuthorizationService, Capability, Principal, WorkspaceBoundary
from kardo_backend.tasks import TaskService


class CodexAdapterTests(unittest.TestCase):
    def test_executor_refusal_is_not_success(self) -> None:
        self.assertTrue(is_executor_refusal(
            "I can't execute this plan because the active developer instruction restricts me to planning."
        ))
        self.assertTrue(is_executor_refusal(
            "Unable to complete: no direct file byte-reading capability is available. "
            "No files were created, no commands were run."
        ))
        self.assertTrue(is_executor_refusal(
            "The write command was blocked by execution policy before it ran. "
            "No file was written, and the approved task remains incomplete."
        ))
        self.assertTrue(is_executor_refusal(
            "The command tool rejected the write command as blocked by policy. "
            "No file was created, and verification was not run."
        ))
        self.assertFalse(is_executor_refusal(
            "Created the requested file and verified its exact bytes."
        ))

    def test_planner_can_analyze_queued_task_read_only_without_execute_lease(self) -> None:
        asyncio.run(self._exercise_planner_without_lease())

    async def _exercise_planner_without_lease(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            workspace = root / "workspace"
            workspace.mkdir()
            database = root / "kardo.sqlite3"
            migrate(database)
            authorization = AuthorizationService(database)
            tasks = TaskService(database, authorization)
            resource = "project:planner-test"
            desktop = Principal(ActorKind.DESKTOP, frozenset({resource}))
            task, _ = tasks.create(
                desktop,
                resource=resource,
                idempotency_key="planner-read-only",
                request={"title": "Plan safely", "prompt": "Inspect and test"},
            )
            client = await CodexAppServer.start(
                [sys.executable, Path(__file__).with_name("codex_fixture_server.py")],
                database_path=database,
                code_home=root / "codex-home",
            )
            try:
                await client.start_thread(
                    task["task_id"],
                    workspace,
                    lease_token=None,
                    boundary=WorkspaceBoundary(workspace),
                    role=AgentRole.PLANNER,
                )
                await client.start_turn(task["task_id"], None, "Return a structured plan")
                while (await client.next_event())["method"] != "turn/completed":
                    pass
                with connect(database) as connection:
                    session_role = connection.execute(
                        "SELECT role FROM codex_sessions WHERE task_id=?", (task["task_id"],)
                    ).fetchone()[0]
                    turn_role = connection.execute(
                        "SELECT role FROM codex_turns WHERE task_id=?", (task["task_id"],)
                    ).fetchone()[0]
                self.assertEqual(session_role, "planner")
                self.assertEqual(turn_role, "planner")
            finally:
                await client.close()

    def test_consultant_is_read_only_and_role_change_is_persisted(self) -> None:
        asyncio.run(self._exercise_roles())

    async def _exercise_roles(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            workspace = root / "workspace"
            workspace.mkdir()
            database = root / "kardo.sqlite3"
            migrate(database)
            authorization = AuthorizationService(database)
            tasks = TaskService(database, authorization)
            resource = "project:role-test"
            user = Principal(ActorKind.USER, frozenset({resource}))
            desktop = Principal(ActorKind.DESKTOP, frozenset({resource}))
            backend = Principal(ActorKind.BACKEND, frozenset({resource}))
            task, _ = tasks.create(
                desktop, resource=resource, idempotency_key="role-test",
                request={"title": "Role policy", "prompt": "review"},
            )
            claim = self._claim(tasks, authorization, task["task_id"], user, backend)
            client = await CodexAppServer.start(
                [sys.executable, Path(__file__).with_name("codex_fixture_server.py")],
                database_path=database, code_home=root / "codex-home",
            )
            try:
                await client.start_thread(
                    task["task_id"], workspace, lease_token=claim["lease_token"],
                    boundary=WorkspaceBoundary(workspace), role=AgentRole.CONSULTANT,
                )
                consultant_turn = await client.start_turn(
                    task["task_id"], claim["lease_token"], "review only",
                )
                while (await client.next_event())["method"] != "turn/completed":
                    pass
                with connect(database) as connection:
                    self.assertEqual(connection.execute(
                        "SELECT role FROM codex_sessions WHERE task_id = ?", (task["task_id"],)
                    ).fetchone()[0], "consultant")
                    self.assertEqual(connection.execute(
                        "SELECT role FROM codex_turns WHERE turn_id = ?", (consultant_turn,)
                    ).fetchone()[0], "consultant")
                await client.resume_thread(
                    task["task_id"], lease_token=claim["lease_token"], role=AgentRole.EXECUTOR,
                )
                with self.assertRaisesRegex(CodexProtocolError, "codex_rpc_error:turn/start"):
                    await client.start_turn(
                        task["task_id"], claim["lease_token"], "rpc-error",
                    )
                with connect(database) as connection:
                    self.assertEqual(connection.execute(
                        "SELECT COUNT(*) FROM codex_turns WHERE task_id = ?", (task["task_id"],)
                    ).fetchone()[0], 1)
                executor_turn = await client.start_turn(
                    task["task_id"], claim["lease_token"], "implement in workspace",
                )
                while (await client.next_event())["method"] != "turn/completed":
                    pass
                with connect(database) as connection:
                    self.assertEqual(connection.execute(
                        "SELECT role FROM codex_sessions WHERE task_id = ?", (task["task_id"],)
                    ).fetchone()[0], "executor")
                    self.assertEqual(connection.execute(
                        "SELECT role FROM codex_turns WHERE turn_id = ?", (executor_turn,)
                    ).fetchone()[0], "executor")
            finally:
                await client.close()

    def test_protocol_lifecycle_resume_and_redacted_event_persistence(self) -> None:
        asyncio.run(self._exercise_lifecycle())

    async def _exercise_lifecycle(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            database = root / "kardo.sqlite3"
            workspace = root / "workspace"
            workspace.mkdir()
            code_home = root / "codex-home"
            migrate(database)
            authorization = AuthorizationService(database)
            tasks = TaskService(database, authorization)
            user = Principal(ActorKind.USER, frozenset({"project:codex-test"}))
            desktop = Principal(ActorKind.DESKTOP, frozenset({"project:codex-test"}))
            backend = Principal(ActorKind.BACKEND, frozenset({"project:codex-test"}))
            task, _ = tasks.create(
                desktop,
                resource="project:codex-test",
                idempotency_key="codex-lifecycle",
                request={"title": "Adapter test", "prompt": "fixture prompt"},
            )
            claim = self._claim(tasks, authorization, task["task_id"], user, backend)
            command = [sys.executable, Path(__file__).with_name("codex_fixture_server.py")]
            client = await CodexAppServer.start(
                command, database_path=database, code_home=code_home
            )
            try:
                thread_id = await client.start_thread(
                    task["task_id"], workspace, lease_token=claim["lease_token"],
                    boundary=WorkspaceBoundary(workspace),
                )
                self.assertEqual(thread_id, "thread-fixture")
                turn_id = await client.start_turn(task["task_id"], claim["lease_token"], "fixture prompt")
                self.assertTrue(turn_id.startswith("turn-kardo-"))
                seen = []
                while True:
                    event = await client.next_event()
                    seen.append(event["method"])
                    if event["method"] == "turn/completed":
                        break
                self.assertIn("item/agentMessage/delta", seen)
                with connect(database) as connection:
                    turn = connection.execute(
                        "SELECT status FROM codex_turns WHERE turn_id = ?", (turn_id,)
                    ).fetchone()
                    event_payloads = [row[0] for row in connection.execute(
                        "SELECT payload_json FROM codex_session_events WHERE task_id = ?", (task["task_id"],)
                    ).fetchall()]
                self.assertEqual(turn["status"], "completed")
                self.assertTrue(event_payloads)
                self.assertNotIn("sk-live-secret-123456", "".join(event_payloads))
                tasks.finish(
                    task["task_id"], lease_token=claim["lease_token"], status="completed"
                )
            finally:
                await client.close()

            with connect(database) as connection:
                session = connection.execute(
                    "SELECT thread_id, status FROM codex_sessions WHERE task_id = ?",
                    (task["task_id"],),
                ).fetchone()
            self.assertEqual(session["thread_id"], thread_id)
            self.assertEqual(session["status"], "completed")

    def test_interrupt_disconnect_and_resume_existing_thread(self) -> None:
        asyncio.run(self._exercise_resume())

    async def _exercise_resume(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            workspace = root / "workspace"
            workspace.mkdir()
            database = root / "kardo.sqlite3"
            migrate(database)
            authorization = AuthorizationService(database)
            tasks = TaskService(database, authorization)
            resource = "project:resume-test"
            user = Principal(ActorKind.USER, frozenset({resource}))
            desktop = Principal(ActorKind.DESKTOP, frozenset({resource}))
            backend = Principal(ActorKind.BACKEND, frozenset({resource}))
            task, _ = tasks.create(
                desktop,
                resource=resource,
                idempotency_key="resume-test",
                request={"title": "Resume test", "prompt": "hold"},
            )
            claim = self._claim(tasks, authorization, task["task_id"], user, backend)
            command = [sys.executable, Path(__file__).with_name("codex_fixture_server.py")]
            code_home = root / "codex-home"
            first = await CodexAppServer.start(command, database_path=database, code_home=code_home)
            await first.start_thread(
                task["task_id"], workspace, lease_token=claim["lease_token"],
                boundary=WorkspaceBoundary(workspace),
            )
            first_turn = await first.start_turn(task["task_id"], claim["lease_token"], "hold")
            await first.interrupt(task["task_id"])
            event = await first.next_event()
            if event["method"] != "turn/completed":
                event = await first.next_event()
            self.assertEqual(event["method"], "turn/completed")
            with connect(database) as connection:
                status = connection.execute(
                    "SELECT status FROM codex_turns WHERE turn_id = ?", (first_turn,)
                ).fetchone()[0]
            self.assertEqual(status, "interrupted")
            await first.close()

            second = await CodexAppServer.start(command, database_path=database, code_home=code_home)
            try:
                resumed_thread = await second.resume_thread(
                    task["task_id"], lease_token=claim["lease_token"]
                )
                self.assertEqual(resumed_thread, "thread-fixture")
                second_turn = await second.start_turn(
                    task["task_id"], claim["lease_token"], "complete after resume"
                )
                while True:
                    event = await second.next_event()
                    if event["method"] == "turn/completed":
                        break
                self.assertNotEqual(first_turn, second_turn)
                with connect(database) as connection:
                    status = connection.execute(
                        "SELECT status FROM codex_turns WHERE turn_id = ?", (second_turn,)
                    ).fetchone()[0]
                self.assertEqual(status, "completed")
                tasks.finish(
                    task["task_id"], lease_token=claim["lease_token"], status="completed"
                )
            finally:
                await second.close()

    def test_isolated_home_unsupported_version_and_approval_fail_closed(self) -> None:
        asyncio.run(self._exercise_fail_closed_paths())

    async def _exercise_fail_closed_paths(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            database = root / "kardo.sqlite3"
            workspace = root / "workspace"
            workspace.mkdir()
            migrate(database)
            authorization = AuthorizationService(database)
            tasks = TaskService(database, authorization)
            user = Principal(ActorKind.USER, frozenset({"project:approval-test"}))
            desktop = Principal(ActorKind.DESKTOP, frozenset({"project:approval-test"}))
            backend = Principal(ActorKind.BACKEND, frozenset({"project:approval-test"}))
            task, _ = tasks.create(
                desktop,
                resource="project:approval-test",
                idempotency_key="approval-test",
                request={"title": "Approval test", "prompt": "fixture"},
            )
            claim = self._claim(tasks, authorization, task["task_id"], user, backend)
            fixture = Path(__file__).with_name("codex_fixture_server.py")
            isolated_home = root / "codex-home"
            client = await CodexAppServer.start(
                [sys.executable, fixture], database_path=database, code_home=isolated_home
            )
            try:
                await client.start_thread(
                    task["task_id"], workspace, lease_token=claim["lease_token"],
                    boundary=WorkspaceBoundary(workspace),
                )
                await client.start_turn(task["task_id"], claim["lease_token"], "needs-approval")
                while True:
                    approval_event = await client.next_event()
                    if approval_event["method"] == "approval_required":
                        break
                self.assertEqual(approval_event["method"], "approval_required")
                with connect(database) as connection:
                    payloads = "".join(
                        row[0] for row in connection.execute(
                            "SELECT payload_json FROM codex_session_events WHERE task_id = ?",
                            (task["task_id"],),
                        ).fetchall()
                    )
                self.assertNotIn("secret-value-123", payloads)
            finally:
                await client.close()

            with self.assertRaisesRegex(CodexProtocolError, "codex_version_unsupported"):
                await CodexAppServer.start(
                    [sys.executable, fixture], database_path=database,
                    code_home=root / "unsupported-home",
                )

            with self.assertRaisesRegex(CodexProtocolError, "separate_from_user_home"):
                await CodexAppServer.start(
                    [sys.executable, fixture], database_path=database,
                    code_home=Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")),
                )

    @staticmethod
    def _claim(tasks, authorization, task_id, user, backend):
        with connect(tasks.database_path) as connection:
            task = connection.execute(
                "SELECT request_digest, resource FROM tasks WHERE task_id = ?", (task_id,)
            ).fetchone()
        approval = authorization.issue_approval(
            user,
            ActionRequest(
                Capability.EXECUTE,
                "task.execute",
                task["resource"],
                target=task_id,
                arguments=(task["request_digest"],),
            ),
        )
        return tasks.claim(
            task_id, principal=backend, approval_token=approval.token, lease_seconds=120
        )


if __name__ == "__main__":
    unittest.main()
