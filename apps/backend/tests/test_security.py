from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
import tempfile
import unittest
from dataclasses import replace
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
    ProcessBoundary,
    ProcessSpec,
    Principal,
    SecurityError,
    WorkspaceBoundary,
    redact_mapping,
    redact_secrets,
)


class AuthorizationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.database = Path(self.temporary.name) / "security.sqlite3"
        self.now = [1_800_000_000]
        migrate(self.database)
        self.authorization = AuthorizationService(self.database, clock=lambda: self.now[0])
        self.resource = "project:alpha"
        self.user = Principal(ActorKind.USER, frozenset({self.resource}))
        self.backend = Principal(ActorKind.BACKEND, frozenset({self.resource}))
        self.model = Principal(ActorKind.MODEL, frozenset({self.resource}))
        self.action = ActionRequest(
            Capability.EXECUTE,
            "file.write",
            self.resource,
            target="C:/Users/test/workspace/src/main.rs",
            arguments=("write", "safe content"),
        )

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def test_action_fields_fail_closed_on_wrong_types(self) -> None:
        with self.assertRaisesRegex(SecurityError, "invalid_capability"):
            ActionRequest("EXECUTE", "process.launch", self.resource)
        with self.assertRaisesRegex(SecurityError, "invalid_resource"):
            ActionRequest(Capability.READ, "file.read", 123)

    def test_approval_is_exactly_scoped_single_use_and_audited(self) -> None:
        approval = self.authorization.issue_approval(self.user, self.action, expires_in_seconds=30)
        wrong_scope = replace(self.action, arguments=("write", "different content"))
        with self.assertRaisesRegex(SecurityError, "approval_scope_mismatch"):
            self.authorization.authorize(
                self.backend, wrong_scope, approval_token=approval.token
            )

        self.authorization.authorize(self.backend, self.action, approval_token=approval.token)
        with self.assertRaisesRegex(SecurityError, "approval_replayed"):
            self.authorization.authorize(self.backend, self.action, approval_token=approval.token)

        with connect(self.database) as connection:
            approval_row = connection.execute(
                "SELECT token_digest, consumed_at FROM security_approvals WHERE approval_id = ?",
                (approval.approval_id,),
            ).fetchone()
            audit_rows = connection.execute(
                "SELECT outcome, reason_code, scope_digest FROM security_audit_events ORDER BY event_id"
            ).fetchall()
        self.assertNotEqual(approval_row["token_digest"], approval.token)
        self.assertIsNotNone(approval_row["consumed_at"])
        self.assertEqual(
            [row["reason_code"] for row in audit_rows],
            ["user_approved", "approval_scope_mismatch", "approval_consumed", "approval_replayed"],
        )
        serialized_audit = json.dumps([dict(row) for row in audit_rows])
        self.assertNotIn(approval.token, serialized_audit)
        self.assertNotIn(self.action.target, serialized_audit)
        self.assertEqual(audit_rows[0]["scope_digest"], self.action.scope_digest)
        self.assertEqual(audit_rows[1]["scope_digest"], wrong_scope.scope_digest)
        self.assertEqual(audit_rows[2]["scope_digest"], self.action.scope_digest)
        self.assertEqual(audit_rows[3]["scope_digest"], self.action.scope_digest)

    def test_expiry_and_model_cannot_grant_or_execute(self) -> None:
        approval = self.authorization.issue_approval(self.user, self.action, expires_in_seconds=2)
        with self.assertRaisesRegex(SecurityError, "execution_actor_denied"):
            self.authorization.authorize(self.model, self.action, approval_token=approval.token)
        self.now[0] += 2
        with self.assertRaisesRegex(SecurityError, "approval_expired"):
            self.authorization.authorize(self.backend, self.action, approval_token=approval.token)
        with self.assertRaisesRegex(SecurityError, "approval_requires_user"):
            self.authorization.issue_approval(self.model, self.action)
        with self.assertRaisesRegex(SecurityError, "approval_required"):
            self.authorization.authorize(self.backend, self.action)

    def test_scope_and_capabilities_fail_closed(self) -> None:
        other = Principal(ActorKind.BACKEND, frozenset({"project:beta"}))
        with self.assertRaisesRegex(SecurityError, "resource_out_of_scope"):
            self.authorization.authorize(other, self.action)
        with self.assertRaisesRegex(SecurityError, "execution_actor_denied"):
            self.authorization.authorize(
                self.model,
                ActionRequest(Capability.ADMIN, "settings.change", self.resource),
            )
        self.authorization.authorize(
            self.model,
            ActionRequest(Capability.PROPOSE, "task.propose", self.resource),
        )
        with self.assertRaisesRegex(SecurityError, "approval_scope_not_executable"):
            self.authorization.issue_approval(
                self.user,
                ActionRequest(Capability.READ, "file.read", self.resource),
            )

    def test_user_can_revoke_only_an_unused_scoped_approval(self) -> None:
        approval = self.authorization.issue_approval(self.user, self.action)
        other_user = Principal(ActorKind.USER, frozenset({"project:beta"}))
        with self.assertRaisesRegex(SecurityError, "resource_out_of_scope"):
            self.authorization.revoke_approval(other_user, approval.approval_id)
        self.assertTrue(self.authorization.revoke_approval(self.user, approval.approval_id))
        with self.assertRaisesRegex(SecurityError, "approval_revoked"):
            self.authorization.authorize(self.backend, self.action, approval_token=approval.token)
        self.assertFalse(self.authorization.revoke_approval(self.user, approval.approval_id))


class WorkspaceBoundaryTests(unittest.TestCase):
    def test_path_traversal_and_symlink_escape_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            workspace = base / "workspace"
            outside = base / "outside"
            workspace.mkdir()
            outside.mkdir()
            boundary = WorkspaceBoundary(workspace)
            self.assertEqual(boundary.resolve("src/new.py"), boundary.root / "src" / "new.py")
            with self.assertRaises(SecurityError):
                boundary.resolve("..\\outside\\secret.txt")

            link = workspace / "external"
            try:
                link.symlink_to(outside, target_is_directory=True)
            except (OSError, NotImplementedError) as error:
                if os.name == "nt":
                    junction = subprocess.run(
                        [
                            os.environ.get("COMSPEC", "cmd.exe"),
                            "/c",
                            "mklink",
                            "/J",
                            str(link),
                            str(outside),
                        ],
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    if junction.returncode != 0:
                        self.skipTest(
                            "Neither symlink nor directory-junction creation is available: "
                            + (junction.stderr.strip() or str(error))
                        )
                else:
                    self.skipTest(f"Symlink creation is unavailable: {error}")
            with self.assertRaises(SecurityError):
                boundary.resolve(link / "secret.txt")

    def test_existing_paths_must_remain_inside_the_resolved_workspace(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "workspace"
            root.mkdir()
            (root / "file.txt").write_text("ok", encoding="utf-8")
            boundary = WorkspaceBoundary(root)
            self.assertEqual(boundary.resolve("file.txt", must_exist=True), boundary.root / "file.txt")
            with self.assertRaisesRegex(SecurityError, "path_outside_workspace_or_invalid"):
                boundary.resolve("missing.txt", must_exist=True)


class ProcessBoundaryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name) / "workspace"
        self.root.mkdir()
        self.database = Path(self.temporary.name) / "security.sqlite3"
        migrate(self.database)
        self.authorization = AuthorizationService(self.database)
        self.resource = "project:process-test"
        self.user = Principal(ActorKind.USER, frozenset({self.resource}))
        self.backend = Principal(ActorKind.BACKEND, frozenset({self.resource}))
        self.boundary = ProcessBoundary(WorkspaceBoundary(self.root), [Path(sys.executable)])

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def test_process_uses_exact_argv_and_requires_approval(self) -> None:
        spec = self.boundary.prepare(
            ProcessSpec(
                Path(sys.executable),
                ("-c", "import sys; print(sys.argv[1])", "literal ; whoami"),
                self.root,
                5.0,
                self.resource,
            )
        )
        approval = self.authorization.issue_approval(self.user, spec.action())
        result = self.boundary.run(
            spec,
            authorization=self.authorization,
            principal=self.backend,
            approval_token=approval.token,
        )
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.decode().strip(), "literal ; whoami")

    def test_process_allowlist_timeout_cwd_and_secret_environment(self) -> None:
        untrusted_boundary = ProcessBoundary(WorkspaceBoundary(self.root), [])
        with self.assertRaisesRegex(SecurityError, "executable_not_allowlisted"):
            untrusted_boundary.prepare(
                ProcessSpec(Path(sys.executable), (), self.root, 2.0, self.resource)
            )

        with self.assertRaisesRegex(SecurityError, "path_outside_workspace_or_invalid"):
            self.boundary.prepare(
                ProcessSpec(Path(sys.executable), (), self.root / "absent", 2.0, self.resource)
            )
        with self.assertRaisesRegex(SecurityError, "process_timeout_out_of_range"):
            self.boundary.prepare(
                ProcessSpec(Path(sys.executable), (), self.root, 0.0, self.resource)
            )
        with self.assertRaisesRegex(SecurityError, "secret_environment_forbidden"):
            self.boundary.prepare(
                ProcessSpec(
                    Path(sys.executable), (), self.root, 2.0, self.resource,
                    environment=(("GH_TOKEN", "must-not-pass"),),
                )
            )
        with self.assertRaisesRegex(SecurityError, "invalid_environment"):
            self.boundary.prepare(
                ProcessSpec(
                    Path(sys.executable), (), self.root, 2.0, self.resource,
                    environment=(("MODE", 7),),
                )
            )

        spec = self.boundary.prepare(
            ProcessSpec(
                Path(sys.executable),
                ("-c", "import time; time.sleep(2)"),
                self.root,
                0.1,
                self.resource,
            )
        )
        approval = self.authorization.issue_approval(self.user, spec.action())
        with self.assertRaises(subprocess.TimeoutExpired):
            self.boundary.run(
                spec,
                authorization=self.authorization,
                principal=self.backend,
                approval_token=approval.token,
            )


class RedactionTests(unittest.TestCase):
    def test_known_secret_forms_and_structured_secret_fields_are_redacted(self) -> None:
        text = "Authorization: Bearer gho_1234567890abcdef OPENAI_API_KEY=sk-live-secret-123456"
        redacted = redact_secrets(text)
        self.assertNotIn("gho_1234567890abcdef", redacted)
        self.assertNotIn("sk-live-secret-123456", redacted)
        structured = redact_mapping(
            {
                "api_key": "never-print", "message": "token=another-secret-value",
                "nested": {"password": "p"},
                "usage": {"input_tokens": 42, "output_tokens": 7, "access_token": "private"},
            }
        )
        serialized = json.dumps(structured)
        self.assertNotIn("never-print", serialized)
        self.assertNotIn("another-secret-value", serialized)
        self.assertNotIn('"p"', serialized)
        self.assertEqual(structured["usage"], {
            "input_tokens": 42, "output_tokens": 7, "access_token": "[REDACTED]",
        })


class RequestBoundaryTests(unittest.TestCase):
    def test_loopback_origin_and_bearer_auth_fail_closed(self) -> None:
        asyncio.run(self._exercise_requests())

    async def _exercise_requests(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            token = "backend-token-for-tests"
            app = create_app(Settings(Path(temporary) / "api.sqlite3", token))
            async with app.router.lifespan_context(app):
                transport = httpx.ASGITransport(app=app)
                async with httpx.AsyncClient(
                    transport=transport, base_url="http://127.0.0.1:49173"
                ) as client:
                    self.assertEqual((await client.get("/health/live")).status_code, 200)
                    self.assertEqual((await client.get("/api/health")).status_code, 401)
                    allowed = await client.get(
                        "/api/health",
                        headers={
                            "Authorization": f"Bearer {token}",
                            "Origin": "tauri://localhost",
                        },
                    )
                    self.assertEqual(allowed.status_code, 200)
                    self.assertEqual(allowed.headers["access-control-allow-origin"], "tauri://localhost")
                    hostile_origin = await client.get(
                        "/health/live", headers={"Origin": "https://attacker.invalid"}
                    )
                    self.assertEqual(hostile_origin.status_code, 403)
                    hostile_host = await client.get(
                        "/health/live", headers={"Host": "attacker.invalid"}
                    )
                    self.assertEqual(hostile_host.status_code, 403)
                    host_with_userinfo = await client.get(
                        "/health/live", headers={"Host": "attacker@localhost"}
                    )
                    self.assertEqual(host_with_userinfo.status_code, 403)

                remote_transport = httpx.ASGITransport(
                    app=app, client=("203.0.113.7", 45000)
                )
                async with httpx.AsyncClient(
                    transport=remote_transport, base_url="http://127.0.0.1:49173"
                ) as remote:
                    response = await remote.get(
                        "/api/health", headers={"Authorization": f"Bearer {token}"}
                    )
                    self.assertEqual(response.status_code, 403)


if __name__ == "__main__":
    unittest.main()
