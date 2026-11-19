from __future__ import annotations

import asyncio
import hashlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

from kardo_backend.ai_orchestrator import PromptOrchestrator, PromptOrchestratorError
from kardo_backend.app import create_app
from kardo_backend.config import Settings
from kardo_backend.codex_runtime import (
    CodexPlannerRuntime,
    CodexRuntimeError,
    _ensure_isolated_keyring,
    discover_codex_command,
)
from kardo_backend.database import connect, migrate
from kardo_backend.memory import MemoryService
from kardo_backend.omniroute import ModelInfo, OmniRouteCompletion
from kardo_backend.security import ActionRequest, ActorKind, AuthorizationService, Capability, Principal, SecurityError
from kardo_backend.tasks import TaskService
from kardo_backend.token_accounting import TokenAccountingService


class PromptOrchestratorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.database = self.root / "kardo.sqlite3"
        migrate(self.database)
        authorization = AuthorizationService(self.database)
        self.tasks = TaskService(self.database, authorization)
        self.memory = MemoryService(self.database)
        self.accounting = TokenAccountingService(self.database)
        self.service = PromptOrchestrator(
            self.database, self.tasks, self.memory, self.accounting
        )
        self.resource = "project:alpha"
        self.desktop = Principal(ActorKind.DESKTOP, frozenset({self.resource}))
        self.task, _ = self.tasks.create(
            self.desktop,
            resource=self.resource,
            idempotency_key="orchestrator-test",
            request={"title": "Test task", "prompt": "Add a scoped memory test"},
        )

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def test_prompt_preparation_is_bounded_scoped_deduplicated_and_redacted(self) -> None:
        self.memory.save(
            scope_type="project", scope_id="alpha",
            content="Scoped memory test project uses unittest and SQLite.", provenance="user-confirmed", consent=True,
        )
        prepared = self.service.prepare(self.desktop, self.task["task_id"])
        self.assertFalse(prepared.duplicate)
        self.assertIn("Scoped memory test project uses unittest and SQLite", prepared.prompt)
        self.assertIn('exactly these top-level keys: title (string), summary (string), steps (array)', prepared.prompt)
        self.assertIn('kind (one of inspect, change, test, review)', prepared.prompt)
        self.assertIn('Do not wrap the JSON in Markdown', prepared.prompt)
        self.assertIn('"depends_on":[]', prepared.prompt)
        self.assertEqual(prepared.run["state"], "prepared")
        self.assertEqual(prepared.run["revision"], 1)
        self.assertEqual(len(prepared.run["context_provenance"]), 1)
        duplicate = self.service.prepare(self.desktop, self.task["task_id"])
        self.assertTrue(duplicate.duplicate)
        self.assertIsNone(duplicate.prompt)
        self.assertEqual(duplicate.run["run_id"], prepared.run["run_id"])

        self.service.assess(
            prepared.run["run_id"],
            state="failed",
            outcome={"reason": "fixture failure", "api_key": "sk-secret-value"},
        )
        with connect(self.database) as connection:
            persisted = "".join(
                str(row[0]) for row in connection.execute(
                    "SELECT context_provenance_json FROM ai_prompt_runs WHERE run_id=?",
                    (prepared.run["run_id"],),
                )
            )
            outcome = connection.execute(
                "SELECT outcome_json FROM ai_prompt_runs WHERE run_id=?",
                (prepared.run["run_id"],),
            ).fetchone()[0]
            event_types = [row[0] for row in connection.execute(
                "SELECT event_type FROM ai_prompt_events WHERE run_id=? ORDER BY event_id",
                (prepared.run["run_id"],),
            )]
        self.assertNotIn("Scoped memory test project", persisted)
        self.assertNotIn("sk-secret-value", outcome)
        self.assertEqual(event_types, ["prompt_prepared", "duplicate_suppressed", "run_assessed"])

    def test_codex_isolated_auth_requires_keyring_and_preserves_conflicting_config(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            safe_home = Path(temporary) / "safe-home"
            _ensure_isolated_keyring(safe_home)
            self.assertIn('cli_auth_credentials_store = "keyring"', (safe_home / "config.toml").read_text(encoding="utf-8"))
            conflicting_home = Path(temporary) / "existing-home"
            conflicting_home.mkdir()
            config = conflicting_home / "config.toml"
            original = 'cli_auth_credentials_store = "file"\n'
            config.write_text(original, encoding="utf-8")
            with self.assertRaisesRegex(CodexRuntimeError, "codex_credential_store_must_use_keyring"):
                _ensure_isolated_keyring(conflicting_home)
            self.assertEqual(config.read_text(encoding="utf-8"), original)

    def test_oversized_planner_input_is_blocked_without_returning_a_prompt(self) -> None:
        oversized, _ = self.tasks.create(
            self.desktop,
            resource=self.resource,
            idempotency_key="orchestrator-oversize",
            request={"title": "Large task", "prompt": "x" * 150_000},
        )
        prepared = self.service.prepare(self.desktop, oversized["task_id"])
        self.assertIsNone(prepared.prompt)
        self.assertEqual(prepared.run["state"], "blocked")
        self.assertEqual(prepared.run["outcome"]["reason_code"], "planner_input_limit_exceeded")

    def test_runs_cannot_be_listed_outside_task_resource_scope(self) -> None:
        other = Principal(ActorKind.DESKTOP, frozenset({"project:other"}))
        with self.assertRaises(SecurityError):
            self.service.list_for_task(other, self.task["task_id"])

    def test_authenticated_api_prepares_and_lists_run_without_leaking_context_in_run_record(self) -> None:
        asyncio.run(self._exercise_api())

    def test_analyze_uses_app_server_fixture_and_stops_at_plan_approval(self) -> None:
        asyncio.run(self._exercise_analyze_with_fixture())

    def test_omniroute_consultant_persists_reported_route_usage(self) -> None:
        asyncio.run(self._exercise_omniroute_consultant())

    def test_omniroute_planner_group_persists_reported_usage_and_deduplicates(self) -> None:
        asyncio.run(self._exercise_omniroute_planner())

    def test_invalid_omniroute_planner_output_preserves_reported_usage(self) -> None:
        asyncio.run(self._exercise_omniroute_planner_invalid_json_preserves_usage())

    def test_unavailable_omniroute_profile_is_blocked_without_budget_or_inference(self) -> None:
        asyncio.run(self._exercise_unavailable_omniroute_profile())

    async def _exercise_unavailable_omniroute_profile(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            workspace = root / "workspace"
            workspace.mkdir()
            token = "omniroute-unavailable-profile-test"
            database = root / "api.sqlite3"
            app = create_app(Settings(database, token))
            async with app.router.lifespan_context(app):
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1:49181",
                    headers={"Authorization": f"Bearer {token}"},
                ) as client:
                    created = await client.post(
                        "/api/tasks", headers={"Idempotency-Key": "omniroute-unavailable-profile"},
                        json={
                            "resource": "project:omni-unavailable", "title": "Use a local planner",
                            "prompt": "Plan a small task", "model_group": "kardo-local",
                        },
                    )
                    self.assertEqual(created.status_code, 201, created.text)
                    task_id = created.json()["task"]["task_id"]
                    with patch.object(
                        type(app.state.omniroute_credentials), "load", return_value="fixture-api-key",
                    ), patch(
                        "kardo_backend.app.OmniRouteClient.models", return_value=[],
                    ), patch(
                        "kardo_backend.app.OmniRouteClient.chat_completion",
                    ) as inference:
                        first = await client.post(
                            f"/api/tasks/{task_id}/orchestrator/analyze",
                            json={"workspace": str(workspace)},
                        )
                        self.assertEqual(first.status_code, 200, first.text)
                        self.assertEqual(first.json()["run"]["state"], "blocked")
                        self.assertEqual(
                            first.json()["run"]["outcome"],
                            {"reason_code": "no_discovered_model_matches_profile", "route_profile": "kardo-local"},
                        )
                        self.assertEqual(first.json()["run"]["provider_id"], "omniroute")
                        second = await client.post(
                            f"/api/tasks/{task_id}/orchestrator/analyze",
                            json={"workspace": str(workspace)},
                        )
                        self.assertEqual(second.status_code, 200, second.text)
                        self.assertTrue(second.json()["duplicate_suppressed"])
                        self.assertEqual(second.json()["run"]["run_id"], first.json()["run"]["run_id"])
                        inference.assert_not_called()
                    with connect(database) as connection:
                        runs = connection.execute(
                            "SELECT COUNT(*) FROM ai_prompt_runs WHERE task_id=?", (task_id,),
                        ).fetchone()[0]
                        reservations = connection.execute(
                            "SELECT COUNT(*) FROM token_reservations WHERE task_id=?", (task_id,),
                        ).fetchone()[0]
                    self.assertEqual(runs, 1)
                    self.assertEqual(reservations, 0)

    async def _exercise_omniroute_planner(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            workspace = root / "workspace"
            workspace.mkdir()
            token = "omniroute-planner-test"
            app = create_app(Settings(root / "api.sqlite3", token))
            async with app.router.lifespan_context(app):
                model = ModelInfo(
                    "actual/planner-model", "fixture-provider", 100_000, 4096,
                    frozenset({"reasoning"}), frozenset({"medium"}),
                )
                completion = OmniRouteCompletion(
                    content=json.dumps({
                        "title": "Plan the task", "summary": "Inspect then report.",
                        "steps": [{
                            "id": "inspect", "title": "Inspect", "description": "Inspect the task scope.",
                            "kind": "inspect", "depends_on": [],
                        }],
                    }),
                    model="actual/planner-model", provider="fixture-provider",
                    input_tokens=23, output_tokens=18, total_tokens=41,
                    cost_usd="0.0001200000", cost_status="reported",
                    estimated_cost_usd=None, price_schedule_version=None,
                    estimated_cost_basis=None,
                    request_id="planner-fixture-request", decision="provider=fixture-provider",
                )
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1:49178",
                    headers={"Authorization": f"Bearer {token}"},
                ) as client:
                    created = await client.post(
                        "/api/tasks", headers={"Idempotency-Key": "omniroute-planner"},
                        json={
                            "resource": "project:omni-planner", "title": "Plan a task",
                            "prompt": "Inspect and report", "model_group": "kardo-planner",
                        },
                    )
                    self.assertEqual(created.status_code, 201)
                    task_id = created.json()["task"]["task_id"]
                    self.assertEqual(created.json()["task"]["request"]["model_group"], "kardo-planner")
                    with patch.object(type(app.state.omniroute_credentials), "load", return_value="fixture-api-key"), patch(
                        "kardo_backend.app.OmniRouteClient.models", return_value=[model],
                    ), patch(
                        "kardo_backend.app.OmniRouteClient.chat_completion", return_value=completion,
                    ) as request:
                        analyzed = await client.post(
                            f"/api/tasks/{task_id}/orchestrator/analyze",
                            json={"workspace": str(workspace)},
                        )
                        self.assertEqual(analyzed.status_code, 200, analyzed.text)
                        request.assert_called_once()
                        self.assertEqual(request.call_args.args[0], "actual/planner-model")
                        self.assertEqual(request.call_args.kwargs["response_format"], {"type": "json_object"})
                        run = analyzed.json()["run"]
                        self.assertEqual(run["state"], "awaiting_approval")
                        self.assertEqual(run["provider_id"], "omniroute")
                        self.assertEqual(run["model_id"], "actual/planner-model")
                        self.assertEqual(run["outcome"]["planner_usage"], {
                            "route_profile": "kardo-planner", "provider": "fixture-provider",
                            "model": "actual/planner-model", "input_tokens": 23, "output_tokens": 18,
                            "provenance": "reported", "cost": "0.0001200000",
                            "estimated_cost_usd": "UNKNOWN", "price_schedule_version": "UNKNOWN",
                            "estimated_cost_basis": "UNKNOWN",
                            "cost_status": "reported", "request_id": "planner-fixture-request",
                        })
                        usage = app.state.ai_orchestrator.accounting.usage_summary("task", task_id)
                        self.assertEqual(usage["reported_input_tokens"], 23)
                        self.assertEqual(usage["reported_output_tokens"], 18)
                        self.assertEqual(usage["estimated_input_tokens"], 0)
                        duplicate = await client.post(
                            f"/api/tasks/{task_id}/orchestrator/analyze",
                            json={"workspace": str(workspace), "model_group": "kardo-planner"},
                        )
                        self.assertEqual(duplicate.status_code, 200, duplicate.text)
                        self.assertTrue(duplicate.json()["duplicate_suppressed"])
                        request.assert_called_once()
                        mismatched = await client.post(
                            f"/api/tasks/{task_id}/orchestrator/analyze",
                            json={"workspace": str(workspace), "model_group": "codex-app-server"},
                        )
                        self.assertEqual(mismatched.status_code, 409)
                        self.assertEqual(mismatched.json()["detail"], "task_model_group_mismatch")
                        request.assert_called_once()

    async def _exercise_omniroute_planner_invalid_json_preserves_usage(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            workspace = root / "workspace"
            workspace.mkdir()
            token = "omniroute-invalid-json-test"
            app = create_app(Settings(root / "api.sqlite3", token))
            async with app.router.lifespan_context(app):
                model = ModelInfo(
                    "ollama/qwen2.5:1.5b", "ollama-local", 100_000, 4096,
                    frozenset(), frozenset(),
                )
                completion = OmniRouteCompletion(
                    content="This is not JSON", model=model.id, provider="ollama-local",
                    input_tokens=31, output_tokens=12, total_tokens=43,
                    cost_usd="0", cost_status="free_or_unpriced", request_id="local-invalid-json",
                    estimated_cost_usd=None, price_schedule_version=None,
                    estimated_cost_basis=None,
                    decision="provider=ollama-local",
                )
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1:49178",
                    headers={"Authorization": f"Bearer {token}"},
                ) as client:
                    created = await client.post(
                        "/api/tasks", headers={"Idempotency-Key": "omniroute-invalid-json"},
                        json={
                            "resource": "project:omni-invalid-json", "title": "Reject malformed local plan",
                            "prompt": "Return a valid plan", "model_group": "kardo-local",
                        },
                    )
                    self.assertEqual(created.status_code, 201, created.text)
                    task_id = created.json()["task"]["task_id"]
                    with patch.object(
                        type(app.state.omniroute_credentials), "load", return_value="fixture-api-key",
                    ), patch(
                        "kardo_backend.app.OmniRouteClient.models", return_value=[model],
                    ), patch(
                        "kardo_backend.app.OmniRouteClient.chat_completion", return_value=completion,
                    ) as request:
                        analyzed = await client.post(
                            f"/api/tasks/{task_id}/orchestrator/analyze", json={"workspace": str(workspace)},
                        )
                    self.assertEqual(analyzed.status_code, 200, analyzed.text)
                    run = analyzed.json()["run"]
                    self.assertEqual(run["state"], "failed")
                    self.assertEqual(run["outcome"]["reason_code"], "omniroute_planner_output_invalid")
                    self.assertEqual(run["outcome"]["planner_usage"], {
                        "route_profile": "kardo-local", "provider": "ollama-local",
                        "model": model.id, "input_tokens": 31, "output_tokens": 12,
                        "provenance": "reported", "cost": "0", "cost_status": "free_or_unpriced",
                        "estimated_cost_usd": "UNKNOWN", "price_schedule_version": "UNKNOWN",
                        "estimated_cost_basis": "UNKNOWN",
                        "request_id": "local-invalid-json",
                    })
                    self.assertEqual(run["usage"], {
                        "input_tokens": 31, "output_tokens": 12, "provenance": "reported",
                        "price_schedule_version": None,
                    })
                    self.assertEqual(request.call_args.kwargs["response_format"], {"type": "json_object"})
                    usage = app.state.ai_orchestrator.accounting.usage_summary("task", task_id)
                    self.assertEqual(usage["reported_input_tokens"], 31)
                    self.assertEqual(usage["reported_output_tokens"], 12)
    async def _exercise_omniroute_consultant(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            workspace = root / "workspace"
            workspace.mkdir()
            token = "omniroute-consultant-test"
            app = create_app(Settings(root / "api.sqlite3", token))
            async with app.router.lifespan_context(app):
                app.state.codex_planner_runtime.command = (
                    sys.executable, str(Path(__file__).with_name("codex_fixture_server.py")),
                )
                app.state.codex_planner_runtime.code_home = root / "codex-home"
                model = ModelInfo(
                    "actual/test-model", "fixture-provider", 100_000, 4096,
                    frozenset({"reasoning"}), frozenset({"medium"}),
                )
                completion = OmniRouteCompletion(
                    content=json.dumps({
                        "overall_assessment": "pass", "findings": [],
                    }), model="actual/test-model", provider="fixture-provider",
                    input_tokens=23, output_tokens=5, total_tokens=28,
                    cost_usd="0.0001200000", cost_status="reported",
                    estimated_cost_usd=None, price_schedule_version=None,
                    estimated_cost_basis=None,
                    request_id="fixture-request-1",
                    decision="strategy=single; provider=fixture-provider; latency_ms=3",
                )
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1:49178",
                    headers={"Authorization": f"Bearer {token}"},
                ) as client:
                    created = await client.post(
                        "/api/tasks", headers={"Idempotency-Key": "omniroute-consultant"},
                        json={"resource": "project:omni", "title": "Check OmniRoute route", "prompt": "Review plan"},
                    )
                    self.assertEqual(created.status_code, 201)
                    task_id = created.json()["task"]["task_id"]
                    analyzed = await client.post(
                        f"/api/tasks/{task_id}/orchestrator/analyze", json={"workspace": str(workspace)},
                    )
                    self.assertEqual(analyzed.status_code, 200, analyzed.text)
                    plan_id = analyzed.json()["plan"]["plan"]["plan_id"]
                    with patch.object(type(app.state.omniroute_credentials), "load", return_value="fixture-api-key"), patch(
                        "kardo_backend.app.OmniRouteClient.models", return_value=[model],
                    ), patch(
                        "kardo_backend.app.OmniRouteClient.chat_completion", return_value=completion,
                    ) as request:
                        consulted = await client.post(
                            f"/api/tasks/{task_id}/orchestrator/consult/{plan_id}",
                            json={"workspace": str(workspace), "provider": "omniroute"},
                        )
                    self.assertEqual(consulted.status_code, 200, consulted.text)
                    request.assert_called_once()
                    run = consulted.json()["run"]
                    usage = run["outcome"]["consultant_usage"]
                    self.assertEqual(run["provider_id"], "codex-app-server")
                    self.assertEqual(usage["provider"], "fixture-provider")
                    self.assertEqual(usage["model"], "actual/test-model")
                    self.assertEqual(run["usage"]["provenance"], "estimated")
                    self.assertEqual(usage["input_tokens"], 23)
                    self.assertEqual(usage["output_tokens"], 5)
                    self.assertEqual(usage["cost_usd"], "0.0001200000")
                    with connect(root / "api.sqlite3") as connection:
                        row = connection.execute(
                            "SELECT provider_id,input_tokens,output_tokens,provenance FROM token_usage WHERE task_id=? AND agent_id='consultant'",
                            (task_id,),
                        ).fetchone()
                    self.assertEqual(tuple(row), ("fixture-provider", 23, 5, "reported"))

    def test_invalid_workspace_does_not_create_or_charge_a_prompt_run(self) -> None:
        asyncio.run(self._exercise_invalid_workspace())

    def test_signed_out_codex_is_recoverably_blocked_before_turn_start(self) -> None:
        asyncio.run(self._exercise_signed_out_codex())

    def test_codex_login_uses_isolated_app_server_home_and_reports_status_without_tokens(self) -> None:
        asyncio.run(self._exercise_codex_login())

    def test_missing_codex_cli_reports_unavailable_and_login_503(self) -> None:
        asyncio.run(self._exercise_missing_codex_cli())

    def test_packaged_codex_runtime_is_preferred_and_invalid_bundle_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            runtime = Path(temporary) / "codex-runtime"
            executable = runtime / "bin" / "codex-app-server.exe"
            executable.parent.mkdir(parents=True)
            executable.write_bytes(b"signed runtime fixture")
            manifest = {
                "version": "0.167.2",
                "target": "x86_64-pc-windows-msvc",
                "variant": "codex-app-server",
                "entrypoint": "bin/codex-app-server.exe",
            }
            manifest_path = runtime / "codex-package.json"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            with patch.dict(os.environ, {"KARDO_CODEX_RUNTIME_DIR": str(runtime)}):
                self.assertEqual(discover_codex_command(), (str(executable.resolve()),))
                manifest_path.write_text(json.dumps({**manifest, "version": "0.167.3"}), encoding="utf-8")
                self.assertIsNone(discover_codex_command())

    async def _exercise_missing_codex_cli(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            token = "codex-auth-missing-cli-test"
            app = create_app(Settings(root / "api.sqlite3", token))
            async with app.router.lifespan_context(app):
                app.state.codex_auth_runtime.command = None
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=app),
                    base_url="http://127.0.0.1:49179",
                    headers={"Authorization": f"Bearer {token}"},
                ) as client:
                    status = await client.get("/api/codex/auth")
                    self.assertEqual(status.status_code, 200)
                    self.assertEqual(status.json(), {
                        "status": "unavailable",
                        "reason_code": "codex_cli_not_found",
                    })
                    login = await client.post("/api/codex/auth/login")
                    self.assertEqual(login.status_code, 503)
                    self.assertEqual(login.json().get("detail"), "codex_cli_not_found")

    def test_executor_lifecycle_cancellation_timeout_and_secret_redaction(self) -> None:
        asyncio.run(self._exercise_executor_lifecycle())

    async def _exercise_executor_lifecycle(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            workspace = root / "workspace"
            workspace.mkdir()
            user = Principal(ActorKind.USER, frozenset({self.resource}))
            backend = Principal(ActorKind.BACKEND, frozenset({self.resource}))
            authorization = AuthorizationService(self.database)
            command = (sys.executable, str(Path(__file__).with_name("codex_fixture_server.py")))
            runtime = CodexPlannerRuntime(self.database, root / "codex-home", command)

            async def claim_task(key: str):
                task, _ = self.tasks.create(
                    self.desktop, resource=self.resource, idempotency_key=key,
                    request={"title": "Execute fixture", "prompt": "Run in the approved workspace"},
                )
                with connect(self.database) as connection:
                    digest = connection.execute(
                        "SELECT request_digest FROM tasks WHERE task_id=?", (task["task_id"],)
                    ).fetchone()[0]
                action = ActionRequest(
                    Capability.EXECUTE, "task.execute", self.resource,
                    target=task["task_id"], arguments=(digest,),
                )
                approval = authorization.issue_approval(user, action)
                return self.tasks.claim(
                    task["task_id"], principal=backend, approval_token=approval.token,
                )

            completed_claim = await claim_task("executor-completed")
            completed = await runtime.execute(
                completed_claim["task_id"], workspace, completed_claim["lease_token"],
                "Return only a status message.", asyncio.Event(), timeout_seconds=5,
            )
            self.assertEqual(completed.state, "succeeded")
            self.assertEqual((completed.input_tokens, completed.output_tokens), (42, 7))
            self.assertTrue(completed.process_evidence["clean_close"])
            self.assertEqual(completed.process_evidence["descendant_cleanup"]["status"], "closed")
            self.assertNotIn("sk-live-secret-123456", completed.output)
            self.assertIn("[REDACTED]", completed.output)
            self.tasks.finish(
                completed_claim["task_id"], lease_token=completed_claim["lease_token"],
                status="completed", result={"turn_id": completed.turn_id, "output": completed.output},
            )
            with connect(self.database) as connection:
                self.assertEqual(connection.execute(
                    "SELECT status FROM codex_turns WHERE turn_id=?", (completed.turn_id,)
                ).fetchone()[0], "completed")
                self.assertEqual(connection.execute(
                    "SELECT status FROM codex_sessions WHERE task_id=?", (completed_claim["task_id"],)
                ).fetchone()[0], "completed")

            cancelled_claim = await claim_task("executor-cancelled")
            cancelled_workspace = root / "cancelled-workspace"
            cancelled_workspace.mkdir()
            cancel_event = asyncio.Event()
            running = asyncio.create_task(runtime.execute(
                cancelled_claim["task_id"], cancelled_workspace, cancelled_claim["lease_token"],
                "hold until interrupted", cancel_event, timeout_seconds=5,
            ))
            await asyncio.sleep(0.1)
            cancel_event.set()
            cancelled = await running
            self.assertEqual(cancelled.state, "cancelled")
            self.assertTrue(cancelled.process_evidence["clean_close"])
            self.tasks.finish(
                cancelled_claim["task_id"], lease_token=cancelled_claim["lease_token"],
                status="cancelled", error={"reason_code": cancelled.reason_code},
            )
            with connect(self.database) as connection:
                self.assertEqual(connection.execute(
                    "SELECT status FROM codex_turns WHERE task_id=?", (cancelled_claim["task_id"],)
                ).fetchone()[0], "interrupted")
                self.assertEqual(connection.execute(
                    "SELECT status FROM tasks WHERE task_id=?", (cancelled_claim["task_id"],)
                ).fetchone()[0], "cancelled")

            failed_claim = await claim_task("executor-failed")
            failed_workspace = root / "failed-workspace"
            failed_workspace.mkdir()
            failed = await runtime.execute(
                failed_claim["task_id"], failed_workspace, failed_claim["lease_token"],
                "fail-turn", asyncio.Event(), timeout_seconds=5,
            )
            self.assertEqual(failed.state, "failed")
            self.assertTrue(failed.process_evidence["root_exit_verified"])
            self.tasks.finish(
                failed_claim["task_id"], lease_token=failed_claim["lease_token"],
                status="failed", error={"reason_code": failed.reason_code},
            )
            with connect(self.database) as connection:
                self.assertEqual(connection.execute(
                    "SELECT status FROM codex_turns WHERE task_id=?", (failed_claim["task_id"],)
                ).fetchone()[0], "failed")
                self.assertEqual(connection.execute(
                    "SELECT status FROM tasks WHERE task_id=?", (failed_claim["task_id"],)
                ).fetchone()[0], "failed")

            denied_claim = await claim_task("executor-policy-denial")
            denied_workspace = root / "denied-workspace"
            denied_workspace.mkdir()
            denied = await runtime.execute(
                denied_claim["task_id"], denied_workspace, denied_claim["lease_token"],
                "fixture-policy-denial", asyncio.Event(), timeout_seconds=5,
            )
            self.assertEqual(denied.state, "failed")
            self.assertEqual(denied.reason_code, "executor_refused")
            self.assertIn("blocked by policy", denied.output)

            approved_request_claim = await claim_task("executor-scoped-command-approval")
            approved_request_workspace = root / "approved-request-workspace"
            approved_request_workspace.mkdir()
            approved_request = await runtime.execute(
                approved_request_claim["task_id"], approved_request_workspace,
                approved_request_claim["lease_token"], "scoped-command-approval",
                asyncio.Event(), timeout_seconds=5,
            )
            self.assertEqual(approved_request.state, "succeeded")
            with connect(self.database) as connection:
                approval_event = connection.execute(
                    "SELECT payload_json FROM codex_session_events WHERE task_id=? "
                    "AND method='server_request:item/commandExecution/requestApproval' "
                    "ORDER BY sequence DESC LIMIT 1", (approved_request_claim["task_id"],),
                ).fetchone()
            self.assertIsNotNone(approval_event)
            self.assertIn('"decision":"accept"', approval_event["payload_json"])
            self.assertNotIn("cmd.exe", approval_event["payload_json"])
            self.assertNotIn("persistent-rule-must-not-be-applied", approval_event["payload_json"])

            out_of_scope_claim = await claim_task("executor-out-of-scope-command-approval")
            out_of_scope_workspace = root / "out-of-scope-workspace"
            out_of_scope_workspace.mkdir()
            out_of_scope = await runtime.execute(
                out_of_scope_claim["task_id"], out_of_scope_workspace,
                out_of_scope_claim["lease_token"], "scoped-command-approval-out-of-scope",
                asyncio.Event(), timeout_seconds=5,
            )
            self.assertEqual(out_of_scope.state, "blocked")
            self.assertEqual(out_of_scope.reason_code, "codex_tool_approval_required")

            timeout_claim = await claim_task("executor-timeout")
            timeout_workspace = root / "timeout-workspace"
            timeout_workspace.mkdir()
            timed_out = await runtime.execute(
                timeout_claim["task_id"], timeout_workspace, timeout_claim["lease_token"],
                "hold until timeout", asyncio.Event(), timeout_seconds=1,
            )
            self.assertEqual(timed_out.state, "incomplete")
            self.assertEqual(timed_out.reason_code, "executor_timeout")
            self.assertTrue(timed_out.process_evidence["root_exit_verified"])

    async def _exercise_analyze_with_fixture(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            database = root / "api.sqlite3"
            workspace = root / "workspace"
            workspace.mkdir()
            token = "codex-fixture-api-test"
            app = create_app(Settings(database, token))
            async with app.router.lifespan_context(app):
                app.state.codex_planner_runtime.command = (
                    sys.executable,
                    str(Path(__file__).with_name("codex_fixture_server.py")),
                )
                app.state.codex_planner_runtime.code_home = root / "codex-fixture-home"
                app.state.codex_auth_runtime.command = app.state.codex_planner_runtime.command
                app.state.codex_auth_runtime.code_home = root / "codex-fixture-home"
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=app),
                    base_url="http://127.0.0.1:49176",
                    headers={"Authorization": f"Bearer {token}"},
                ) as client:
                    created = await client.post(
                        "/api/tasks",
                        headers={"Idempotency-Key": "api-codex-planner"},
                        json={
                            "resource": "project:codex-planner",
                            "title": "Prepare a bounded implementation plan",
                            "prompt": "Inspect and propose a one-step plan",
                            "expected_artifact": {
                                "path": "result.txt",
                                "sha256": hashlib.sha256(b"SPRINT16B_ARTIFACT_OK\n").hexdigest(),
                            },
                        },
                    )
                    self.assertEqual(created.status_code, 201)
                    task_id = created.json()["task"]["task_id"]
                    analyzed = await client.post(
                        f"/api/tasks/{task_id}/orchestrator/analyze",
                        json={"workspace": str(workspace)},
                    )
                    self.assertEqual(analyzed.status_code, 200, analyzed.text)
                    payload = analyzed.json()
                    self.assertEqual(payload["run"]["state"], "awaiting_approval")
                    self.assertEqual(payload["plan"]["state"], "awaiting_approval")
                    self.assertEqual(payload["plan"]["plan"]["status"], "validated")
                    task = (await client.get(f"/api/tasks/{task_id}")).json()
                    self.assertEqual(task["status"], "queued")
                    runs = (await client.get(f"/api/tasks/{task_id}/orchestrator/runs")).json()["runs"]
                    self.assertEqual(len(runs), 1)
                    self.assertEqual(runs[0]["provider_id"], "codex-app-server")
                    self.assertEqual(runs[0]["usage"]["provenance"], "estimated")
                    self.assertEqual(runs[0]["outcome"]["assessment"], "planner_plan_requires_user_review")
                    plan_id = payload["plan"]["plan"]["plan_id"]
                    consulted = await client.post(
                        f"/api/tasks/{task_id}/orchestrator/consult/{plan_id}",
                        json={"workspace": str(workspace)},
                    )
                    self.assertEqual(consulted.status_code, 200, consulted.text)
                    self.assertEqual(consulted.json()["review"]["overall_assessment"], "needs_changes")
                    self.assertEqual(consulted.json()["run"]["state"], "awaiting_approval")
                    self.assertEqual(consulted.json()["run"]["usage"]["provenance"], "estimated")
                    duplicate_review = await client.post(
                        f"/api/tasks/{task_id}/orchestrator/consult/{plan_id}",
                        json={"workspace": str(workspace)},
                    )
                    self.assertTrue(duplicate_review.json()["duplicate_suppressed"])
                    approved = await client.post(
                        f"/api/tasks/{task_id}/plans/{plan_id}/approve"
                    )
                    self.assertEqual(approved.status_code, 200, approved.text)
                    self.assertEqual(approved.json()["state"], "ready")
                    self.assertEqual(approved.json()["plan"]["status"], "approved")
                    self.assertEqual((await client.get(f"/api/tasks/{task_id}")).json()["status"], "queued")
                    repeated = await client.post(
                        f"/api/tasks/{task_id}/plans/{plan_id}/approve"
                    )
                    self.assertEqual(repeated.status_code, 200)
                    self.assertEqual(repeated.json()["state"], "ready")
                    execute = await client.post(
                        f"/api/tasks/{task_id}/orchestrator/execute",
                        json={"plan_id": plan_id, "workspace": str(workspace)},
                    )
                    self.assertEqual(execute.status_code, 200, execute.text)
                    self.assertTrue(execute.json()["accepted"])
                    for _ in range(100):
                        task_state = (await client.get(f"/api/tasks/{task_id}")).json()
                        run_records = (await client.get(
                            f"/api/tasks/{task_id}/orchestrator/runs"
                        )).json()["runs"]
                        if task_state["status"] != "running":
                            break
                        await asyncio.sleep(0.02)
                    self.assertEqual(task_state["status"], "completed", run_records)
                    self.assertEqual(run_records[0]["state"], "succeeded")
                    self.assertEqual(run_records[0]["provider_id"], "codex-app-server")
                    self.assertEqual(run_records[0]["outcome"]["usage"]["input_tokens"], 42)
                    self.assertEqual(run_records[0]["outcome"]["usage"]["output_tokens"], 7)
                    self.assertEqual(run_records[0]["outcome"]["usage"]["provenance"], "reported")
                    self.assertEqual(run_records[0]["outcome"]["usage"]["model"], "UNKNOWN")
                    self.assertTrue(run_records[0]["outcome"]["executor"]["process_evidence"]["clean_close"])
                    process_snapshots = run_records[0]["outcome"]["executor"]["process_evidence"]["snapshots"]
                    self.assertTrue(any(item["stage"] == "turn_running" for item in process_snapshots))
                    self.assertTrue(any(item["stage"] == "before_root_shutdown" for item in process_snapshots))
                    self.assertEqual(run_records[0]["outcome"]["task_result_validation"], "passed")
                    self.assertEqual(run_records[0]["outcome"]["executor"]["artifact_validation"]["status"], "passed")
                    self.assertEqual(
                        run_records[0]["outcome"]["executor"]["artifact_validation"]["actual_sha256"],
                        hashlib.sha256(b"SPRINT16B_ARTIFACT_OK\n").hexdigest(),
                    )
                    with connect(database) as connection:
                        usage_totals = connection.execute(
                            "SELECT COALESCE(SUM(input_tokens),0),COALESCE(SUM(output_tokens),0),"
                            "MIN(provenance),MAX(provenance) FROM token_usage WHERE task_id=?",
                            (task_id,),
                        ).fetchone()
                    self.assertEqual(run_records[0]["usage"]["input_tokens"], usage_totals[0])
                    self.assertEqual(run_records[0]["usage"]["output_tokens"], usage_totals[1])
                    self.assertEqual(run_records[0]["usage"]["provenance"], "estimated")
                    self.assertEqual((usage_totals[2], usage_totals[3]), ("estimated", "reported"))
                    output = run_records[0]["outcome"]["executor"]["output"]
                    evidence = run_records[0]["outcome"]["result_evidence"]
                    self.assertEqual(evidence["kind"], "redacted_codex_app_server_output")
                    self.assertEqual(evidence["algorithm"], "sha256")
                    self.assertEqual(evidence["sha256"], hashlib.sha256(output.encode("utf-8")).hexdigest())
                    self.assertEqual(evidence["utf8_bytes"], len(output.encode("utf-8")))
                    self.assertEqual(task_state["result"]["output_integrity"], evidence)
                    self.assertNotIn("sk-live-secret-123456", str(run_records[0]))

                    cancel_workspace = root / "cancel-workspace"
                    cancel_workspace.mkdir()
                    cancelled_task = await client.post(
                        "/api/tasks",
                        headers={"Idempotency-Key": "api-codex-cancel"},
                        json={
                            "resource": "project:codex-planner",
                            "title": "Cancel a running execution",
                            "prompt": "hold until cancellation is requested",
                        },
                    )
                    self.assertEqual(cancelled_task.status_code, 201)
                    cancelled_id = cancelled_task.json()["task"]["task_id"]
                    cancelled_analysis = await client.post(
                        f"/api/tasks/{cancelled_id}/orchestrator/analyze",
                        json={"workspace": str(cancel_workspace)},
                    )
                    self.assertEqual(cancelled_analysis.status_code, 200, cancelled_analysis.text)
                    cancelled_plan_id = cancelled_analysis.json()["plan"]["plan"]["plan_id"]
                    cancelled_approval = await client.post(
                        f"/api/tasks/{cancelled_id}/plans/{cancelled_plan_id}/approve"
                    )
                    self.assertEqual(cancelled_approval.status_code, 200)
                    cancelled_execution = await client.post(
                        f"/api/tasks/{cancelled_id}/orchestrator/execute",
                        json={"plan_id": cancelled_plan_id, "workspace": str(cancel_workspace)},
                    )
                    self.assertEqual(cancelled_execution.status_code, 200, cancelled_execution.text)
                    repeated_execution = await client.post(
                        f"/api/tasks/{cancelled_id}/orchestrator/execute",
                        json={"plan_id": cancelled_plan_id, "workspace": str(cancel_workspace)},
                    )
                    self.assertEqual(repeated_execution.status_code, 200, repeated_execution.text)
                    self.assertTrue(repeated_execution.json()["duplicate_suppressed"])
                    cancel_result = await client.post(
                        f"/api/tasks/{cancelled_id}/orchestrator/cancel"
                    )
                    self.assertEqual(cancel_result.status_code, 200, cancel_result.text)
                    for _ in range(100):
                        cancelled_state = (await client.get(f"/api/tasks/{cancelled_id}")).json()
                        if cancelled_state["status"] != "running":
                            break
                        await asyncio.sleep(0.02)
                    cancelled_runs = (await client.get(
                        f"/api/tasks/{cancelled_id}/orchestrator/runs"
                    )).json()["runs"]
                    self.assertEqual(cancelled_state["status"], "cancelled")
                    self.assertEqual(cancelled_runs[0]["state"], "cancelled", cancelled_runs)
                    self.assertEqual(cancelled_runs[0]["outcome"]["executor_state"], "cancelled")
                    self.assertEqual(cancelled_runs[0]["outcome"]["executor"]["executor_state"], "cancelled")

            restarted_app = create_app(Settings(database, token))
            async with restarted_app.router.lifespan_context(restarted_app):
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=restarted_app),
                    base_url="http://127.0.0.1:49176",
                    headers={"Authorization": f"Bearer {token}"},
                ) as client:
                    persisted_task = (await client.get(f"/api/tasks/{task_id}")).json()
                    persisted_runs = (await client.get(
                        f"/api/tasks/{task_id}/orchestrator/runs"
                    )).json()["runs"]
                    persisted_cancelled = (await client.get(f"/api/tasks/{cancelled_id}")).json()
                    self.assertEqual(persisted_task["status"], "completed")
                    self.assertEqual(persisted_runs[0]["state"], "succeeded")
                    self.assertEqual(persisted_runs[0]["outcome"]["usage"]["input_tokens"], 42)
                    self.assertEqual(persisted_cancelled["status"], "cancelled")

    async def _exercise_invalid_workspace(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            database = root / "api.sqlite3"
            token = "invalid-workspace-api-test"
            app = create_app(Settings(database, token))
            async with app.router.lifespan_context(app):
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=app),
                    base_url="http://127.0.0.1:49177",
                    headers={"Authorization": f"Bearer {token}"},
                ) as client:
                    created = await client.post(
                        "/api/tasks",
                        headers={"Idempotency-Key": "api-invalid-workspace"},
                        json={
                            "resource": "project:invalid-workspace",
                            "title": "Validate workspace first",
                            "prompt": "No run should be persisted for an invalid workspace",
                        },
                    )
                    task_id = created.json()["task"]["task_id"]
                    analyzed = await client.post(
                        f"/api/tasks/{task_id}/orchestrator/analyze",
                        json={"workspace": str(root / "missing")},
                    )
                    self.assertEqual(analyzed.status_code, 403)
                    runs = await client.get(f"/api/tasks/{task_id}/orchestrator/runs")
                    self.assertEqual(runs.json()["runs"], [])
                    with connect(database) as connection:
                        reservations = connection.execute(
                            "SELECT COUNT(*) FROM token_reservations"
                        ).fetchone()[0]
                    self.assertEqual(reservations, 0)

    async def _exercise_signed_out_codex(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            workspace = root / "workspace"
            workspace.mkdir()
            token = "signed-out-codex-api-test"
            app = create_app(Settings(root / "api.sqlite3", token))
            async with app.router.lifespan_context(app):
                runtime = app.state.codex_planner_runtime
                runtime.command = (sys.executable, str(Path(__file__).with_name("codex_fixture_server.py")))
                runtime.code_home = root / "signed-out-codex-home"
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=app),
                    base_url="http://127.0.0.1:49178",
                    headers={"Authorization": f"Bearer {token}"},
                ) as client:
                    created = await client.post(
                        "/api/tasks",
                        headers={"Idempotency-Key": "api-signed-out-codex"},
                        json={
                            "resource": "project:signed-out-codex",
                            "title": "Require an explicit Codex connection",
                            "prompt": "The run should remain recoverable without authentication",
                        },
                    )
                    task_id = created.json()["task"]["task_id"]
                    analyzed = await client.post(
                        f"/api/tasks/{task_id}/orchestrator/analyze",
                        json={"workspace": str(workspace)},
                    )
                    self.assertEqual(analyzed.status_code, 200)
                    self.assertEqual(analyzed.json()["run"]["state"], "blocked")
                    self.assertEqual(
                        analyzed.json()["run"]["outcome"]["reason_code"],
                        "codex_login_required",
                    )

    async def _exercise_codex_login(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            token = "codex-auth-api-test"
            app = create_app(Settings(root / "api.sqlite3", token))
            async with app.router.lifespan_context(app):
                runtime = app.state.codex_auth_runtime
                runtime.command = (sys.executable, str(Path(__file__).with_name("codex_fixture_server.py")))
                runtime.code_home = root / "signed-out-auth-home"
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=app),
                    base_url="http://127.0.0.1:49179",
                    headers={"Authorization": f"Bearer {token}"},
                ) as client:
                    signed_out = await client.get("/api/codex/auth")
                    self.assertEqual(signed_out.json()["status"], "signed_out")
                    login = await client.post("/api/codex/auth/login")
                    self.assertEqual(login.status_code, 200, login.text)
                    self.assertEqual(login.json()["status"], "pending")
                    self.assertEqual(
                        login.json()["login_url"],
                        "https://auth.openai.com/authorize?fixture=1",
                    )
                    self.assertNotIn("accessToken", str(login.json()))
                    self.assertNotIn("refreshToken", str(login.json()))
                    for _ in range(20):
                        status = await client.get("/api/codex/auth")
                        if status.json()["status"] == "connected":
                            break
                        await asyncio.sleep(0.02)
                    self.assertEqual(status.json()["status"], "connected")

    async def _exercise_api(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            database = Path(temporary) / "api.sqlite3"
            token = "prompt-orchestrator-api-test"
            app = create_app(Settings(database, token))
            async with app.router.lifespan_context(app):
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=app),
                    base_url="http://127.0.0.1:49175",
                    headers={"Authorization": f"Bearer {token}"},
                ) as client:
                    created = await client.post(
                        "/api/tasks",
                        headers={"Idempotency-Key": "api-orchestrator"},
                        json={
                            "resource": "project:api-orchestrator",
                            "title": "Prepare a task",
                            "prompt": "Use task-scoped context",
                        },
                    )
                    task_id = created.json()["task"]["task_id"]
                    saved = await client.post(
                        "/api/memory",
                        json={
                            "scope_type": "project",
                            "scope_id": "api-orchestrator",
                            "content": "Task-scoped memory context.",
                            "provenance": "user-confirmed",
                            "consent": True,
                        },
                    )
                    self.assertEqual(saved.status_code, 200)
                    first = await client.post(f"/api/tasks/{task_id}/orchestrator/prepare")
                    self.assertEqual(first.status_code, 200)
                    self.assertIn("Task-scoped memory context", first.json()["prompt"])
                    second = await client.post(f"/api/tasks/{task_id}/orchestrator/prepare")
                    self.assertTrue(second.json()["duplicate_suppressed"])
                    self.assertIsNone(second.json()["prompt"])
                    runs = await client.get(f"/api/tasks/{task_id}/orchestrator/runs")
                    self.assertEqual(runs.status_code, 200)
                    self.assertEqual(len(runs.json()["runs"]), 1)
                    self.assertNotIn("Task-scoped memory context", str(runs.json()))
                    unauthorized = httpx.AsyncClient(
                        transport=httpx.ASGITransport(app=app),
                        base_url="http://127.0.0.1:49175",
                    )
                    async with unauthorized:
                        denied = await unauthorized.get(f"/api/tasks/{task_id}/orchestrator/runs")
                    self.assertEqual(denied.status_code, 401)


if __name__ == "__main__":
    unittest.main()
