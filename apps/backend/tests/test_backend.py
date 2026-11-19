from __future__ import annotations

import os
import socket
import subprocess
import sys
import tempfile
import asyncio
import unittest
import json
import urllib.error
import urllib.request
from pathlib import Path

import httpx

from kardo_backend.app import create_app
from kardo_backend.config import Settings
from kardo_backend.credential_store import CredentialStore
from kardo_backend.database import MigrationError, connect, migrate
from kardo_backend.doctor import collect_diagnostics
from kardo_backend.omniroute import ModelInfo
from kardo_backend.security import ActorKind, AuthorizationService, Principal
from kardo_backend.tasks import TaskService


class MigrationTests(unittest.TestCase):
    def test_empty_database_upgrades_to_current_schema_and_wal(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            database = Path(temporary) / "empty.sqlite3"
            self.assertEqual(migrate(database), 14)
            self.assertEqual(migrate(database), 14)
            with connect(database) as connection:
                self.assertEqual(connection.execute("PRAGMA journal_mode").fetchone()[0], "wal")
                self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 14)
                self.assertEqual(
                    connection.execute("SELECT COUNT(*) FROM schema_migrations").fetchone()[0], 14
                )

    def test_prior_version_upgrade_preserves_data(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            database = Path(temporary) / "prior.sqlite3"
            self.assertEqual(migrate(database, target_version=1), 1)
            with connect(database) as connection:
                connection.execute(
                    "INSERT INTO app_settings(key, value) VALUES (?, ?)",
                    ("theme", "system"),
                )
                connection.commit()
            self.assertEqual(migrate(database), 14)
            with connect(database) as connection:
                row = connection.execute(
                    "SELECT value, updated_at FROM app_settings WHERE key = ?", ("theme",)
                ).fetchone()
                self.assertEqual(row["value"], "system")
                self.assertTrue(row["updated_at"])

    def test_changed_applied_migration_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            database = Path(temporary) / "tampered.sqlite3"
            migrate(database)
            with connect(database) as connection:
                connection.execute(
                    "UPDATE schema_migrations SET checksum = ? WHERE version = 1", ("bad",)
                )
                connection.commit()
            with self.assertRaises(MigrationError):
                migrate(database)

    def test_sprint16b_migration_preserves_codex_history_and_adds_planner_role(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            database = Path(temporary) / "sprint16b.sqlite3"
            self.assertEqual(migrate(database, target_version=11), 11)
            authorization = AuthorizationService(database)
            tasks = TaskService(database, authorization)
            principal = Principal(ActorKind.DESKTOP, frozenset({"project:migration"}))
            task, _ = tasks.create(
                principal,
                resource="project:migration",
                idempotency_key="before-0012",
                request={"title": "Before migration", "prompt": "preserve session"},
            )
            with connect(database) as connection:
                connection.execute(
                    """INSERT INTO codex_sessions
                       (task_id,thread_id,workspace,codex_version,status,created_at,updated_at,role)
                       VALUES(?,?,?,?,?,?,?,'executor')""",
                    (task["task_id"], "thread-before-0012", temporary, "0.167.2", "active", 1, 1),
                )
                connection.execute(
                    """INSERT INTO codex_turns
                       (turn_id,task_id,status,started_at,role) VALUES(?,?,'running',1,'executor')""",
                    ("turn-before-0012", task["task_id"]),
                )
                connection.execute(
                    """INSERT INTO codex_session_events
                       (task_id,turn_id,sequence,method,payload_json,occurred_at)
                       VALUES(?,? ,1,'turn/started','{}',1)""",
                    (task["task_id"], "turn-before-0012"),
                )
                connection.commit()

            self.assertEqual(migrate(database), 14)
            with connect(database) as connection:
                connection.execute(
                    "UPDATE codex_sessions SET role='planner' WHERE task_id=?", (task["task_id"],)
                )
                connection.execute(
                    "UPDATE codex_turns SET role='planner' WHERE turn_id='turn-before-0012'"
                )
                self.assertEqual(
                    connection.execute(
                        "SELECT thread_id,role FROM codex_sessions WHERE task_id=?", (task["task_id"],)
                    ).fetchone()["thread_id"],
                    "thread-before-0012",
                )
                self.assertEqual(
                    connection.execute("SELECT role FROM codex_sessions WHERE task_id=?", (task["task_id"],)).fetchone()[0],
                    "planner",
                )
                self.assertEqual(
                    connection.execute("SELECT COUNT(*) FROM codex_session_events WHERE task_id=?", (task["task_id"],)).fetchone()[0],
                    1,
                )
                self.assertEqual(connection.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_orchestration_cancellation_migration_preserves_runs_and_foreign_keys(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            database = Path(temporary) / "orchestration-cancel.sqlite3"
            self.assertEqual(migrate(database, target_version=12), 12)
            authorization = AuthorizationService(database)
            tasks = TaskService(database, authorization)
            principal = Principal(ActorKind.DESKTOP, frozenset({"project:migration"}))
            task, _ = tasks.create(
                principal, resource="project:migration", idempotency_key="cancel-v13",
                request={"title": "Cancelled run", "prompt": "preserve the record"},
            )
            with connect(database) as connection:
                connection.execute(
                    "INSERT INTO orchestration_runs(task_id,state,planner_role,reason_code,created_at,updated_at) "
                    "VALUES(?, 'blocked', 'planner', 'before_v13', 1, 2)",
                    (task["task_id"],),
                )
                connection.commit()
            self.assertEqual(migrate(database), 14)
            with connect(database) as connection:
                row = connection.execute(
                    "SELECT state,planner_role,reason_code,updated_at FROM orchestration_runs WHERE task_id=?",
                    (task["task_id"],),
                ).fetchone()
                self.assertEqual(tuple(row), ("blocked", "planner", "before_v13", 2))
                connection.execute(
                    "UPDATE orchestration_runs SET state='cancelled',reason_code='task_cancelled' WHERE task_id=?",
                    (task["task_id"],),
                )
                self.assertEqual(connection.execute("PRAGMA foreign_key_check").fetchall(), [])


class ApiTests(unittest.TestCase):
    def test_health_requires_authentication_and_doctor_is_read_only(self) -> None:
        asyncio.run(self._exercise_api())

    def test_locale_setting_is_authenticated_validated_and_persistent(self) -> None:
        asyncio.run(self._exercise_locale_setting())

    async def _exercise_locale_setting(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            database = Path(temporary) / "locale.sqlite3"
            token = "locale-test-token"
            app = create_app(Settings(database_path=database, api_token=token))
            async with app.router.lifespan_context(app):
                transport = httpx.ASGITransport(app=app)
                async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1:49173") as client:
                    self.assertEqual((await client.get("/api/settings/locale")).status_code, 401)
                    headers = {"Authorization": f"Bearer {token}"}
                    self.assertEqual((await client.get("/api/settings/locale", headers=headers)).json(), {"locale": "en"})
                    self.assertEqual((await client.put("/api/settings/locale", headers=headers, json={"locale": "tr"})).json(), {"locale": "tr"})
                    self.assertEqual((await client.get("/api/settings/locale", headers=headers)).json(), {"locale": "tr"})
                    self.assertEqual((await client.put("/api/settings/locale", headers=headers, json={"locale": "fr"})).status_code, 422)

    async def _exercise_api(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            database = Path(temporary) / "api.sqlite3"
            token = "unit-test-token-never-logged"
            app = create_app(Settings(database_path=database, api_token=token))
            async with app.router.lifespan_context(app):
                transport = httpx.ASGITransport(app=app)
                async with httpx.AsyncClient(
                    transport=transport, base_url="http://127.0.0.1:49173"
                ) as client:
                    self.assertEqual((await client.get("/health/live")).status_code, 200)
                    self.assertEqual((await client.get("/api/health")).status_code, 401)
                    self.assertEqual(
                        (
                            await client.get(
                                "/api/health", headers={"Authorization": "Bearer bad"}
                            )
                        ).status_code,
                        401,
                    )
                    headers = {"Authorization": f"Bearer {token}"}
                    response = await client.get("/api/health", headers=headers)
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(response.json()["schema_version"], 14)
                    before = database.stat().st_mtime_ns
                    doctor = await client.get("/api/doctor", headers=headers)
                    after = database.stat().st_mtime_ns
                    self.assertEqual(doctor.status_code, 200)
                    self.assertIn("python", doctor.json()["tools"])
                    self.assertEqual(before, after)

    def test_omniroute_credential_api_is_authenticated_and_never_echoes_secret(self) -> None:
        asyncio.run(self._exercise_omniroute_credential_api())

    def test_omniroute_management_is_separate_redacted_and_owns_only_created_accounts(self) -> None:
        asyncio.run(self._exercise_omniroute_management_api())

    async def _exercise_omniroute_management_api(self) -> None:
        from unittest.mock import patch

        from kardo_backend.omniroute import OmniRouteError
        from tests.test_credential_store import _TestProtector

        with tempfile.TemporaryDirectory() as temporary:
            database = Path(temporary) / "management.sqlite3"
            token = "management-local-test-token"
            app = create_app(Settings(database_path=database, api_token=token))
            async with app.router.lifespan_context(app):
                management_path = Path(temporary) / "credentials" / "management.dpapi"
                app.state.omniroute_management_credentials = CredentialStore(
                    management_path, _TestProtector(),
                )
                app.state.omniroute_management_credentials.save("fixture-valid-management-token")
                transport = httpx.ASGITransport(app=app)
                async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1") as client:
                    headers = {"Authorization": f"Bearer {token}"}
                    self.assertEqual((await client.get("/api/omniroute/provider-connections")).status_code, 401)

                    class FakeManagementClient:
                        next_created_id = "kardo-1"
                        created_payload = None
                        updated_payload = None
                        deleted_ids = []
                        create_calls = []
                        provider_rows = [
                            {"id": "existing-1", "provider": "openai", "authType": "apikey", "name": "existing", "url": "https://example.invalid", "apiKey": "existing****key1"},
                        ]

                        def __init__(self, *, management_token: str) -> None:
                            self.management_token = management_token

                        def list_provider_connections(self):
                            if self.management_token == "fixture-invalid-management-token":
                                raise OmniRouteError("omniroute_management_auth_required", status_code=401)
                            return list(self.__class__.provider_rows)

                        def create_provider_connection(self, payload):
                            self.created_payload = payload
                            self.__class__.created_payload = payload
                            self.__class__.create_calls.append(payload)
                            self.management_token = payload.get("apiKey", self.management_token)
                            created = {"id": self.__class__.next_created_id, "provider": payload["provider"], "authType": "apikey", "name": payload["name"], "url": payload["url"], "apiKey": payload.get("apiKey"), "providerSpecificData": payload.get("providerSpecificData")}
                            if not any(row["id"] == created["id"] for row in self.__class__.provider_rows):
                                key = payload.get("apiKey")
                                created["apiKey"] = key[:8] + "****" + key[-4:] if isinstance(key, str) and key else None
                                self.__class__.provider_rows.append(created)
                            else:
                                created["apiKey"] = None
                            return created

                        def update_provider_connection(self, connection_id, payload):
                            self.__class__.updated_payload = payload
                            return {"id": connection_id, "provider": "gemini", "name": "changed", "url": payload.get("url", "https://example.invalid")}

                        def delete_provider_connection(self, connection_id):
                            self.__class__.deleted_ids.append(connection_id)
                            self.__class__.provider_rows = [row for row in self.__class__.provider_rows if row["id"] != connection_id]
                            self.deleted_id = connection_id

                        def test_provider_connection(self, connection_id):
                            return {"success": True, "apiKey": "do-not-return"}

                        def provider_models(self, connection_id):
                            return {"models": ["model-a"]}

                    with patch("kardo_backend.app.OmniRouteClient", FakeManagementClient):
                        FakeManagementClient.deleted_ids = []
                        FakeManagementClient.create_calls = []
                        FakeManagementClient.provider_rows = [
                            {"id": "existing-1", "provider": "openai", "authType": "apikey", "name": "existing", "url": "https://example.invalid", "apiKey": "existing****key1"},
                        ]
                        bad = await client.put(
                            "/api/omniroute/management/credential", headers=headers,
                            json={"credential": "fixture-invalid-management-token"},
                        )
                        self.assertEqual(bad.status_code, 401)
                        self.assertEqual(app.state.omniroute_management_credentials.load(), "fixture-valid-management-token")

                        saved = await client.put(
                            "/api/omniroute/management/credential", headers=headers,
                            json={"credential": "fixture-new-management-token"},
                        )
                        self.assertEqual(saved.status_code, 200)
                        self.assertNotIn(b"fixture-new-management-token", management_path.read_bytes())
                        created = await client.post("/api/omniroute/provider-connections", headers=headers, json={
                            "provider": "gemini", "name": "test account", "url": "https://example.invalid/v1",
                            "api_key": "fixture-provider-secret",
                            "provider_specific_data": {"serviceAccountKey": "fixture-vertex-private"},
                        })
                        self.assertEqual(created.status_code, 200)
                        self.assertNotIn("fixture-provider-secret", created.text)
                        self.assertNotIn("fixture-vertex-private", created.text)
                        call_count = len(FakeManagementClient.create_calls)
                        duplicate_key = await client.post("/api/omniroute/provider-connections", headers=headers, json={
                            "provider": "gemini", "name": "same key", "url": "https://example.invalid/v1",
                            "api_key": "fixture-provider-secret",
                        })
                        self.assertEqual(duplicate_key.status_code, 409)
                        self.assertEqual(len(FakeManagementClient.create_calls), call_count)
                        FakeManagementClient.provider_rows.append({
                            "id": "unmasked-existing", "provider": "gemini", "authType": "apikey",
                            "name": "existing without safe mask", "url": "https://example.invalid/v1",
                        })
                        unavailable_check = await client.post("/api/omniroute/provider-connections", headers=headers, json={
                            "provider": "gemini", "name": "must fail closed", "url": "https://example.invalid/v1",
                            "api_key": "fourth-provider-key-8765",
                        })
                        self.assertEqual(unavailable_check.status_code, 503)
                        self.assertEqual(len(FakeManagementClient.create_calls), call_count)
                        FakeManagementClient.provider_rows.pop()
                        collision = await client.post("/api/omniroute/provider-connections", headers=headers, json={
                            "provider": "gemini", "name": "duplicate id", "url": "https://example.invalid/v1",
                            "api_key": "second-provider-key-2345",
                        })
                        self.assertEqual(collision.status_code, 409)
                        self.assertEqual(FakeManagementClient.deleted_ids, [])
                        with connect(database) as connection:
                            connection.execute(
                                """CREATE TRIGGER fail_provider_tracking
                                   BEFORE INSERT ON omniroute_managed_connections
                                   WHEN NEW.connection_id = 'tracking-fail'
                                   BEGIN SELECT RAISE(ABORT, 'forced tracking failure'); END"""
                            )
                        FakeManagementClient.next_created_id = "tracking-fail"
                        tracking_failure = await client.post("/api/omniroute/provider-connections", headers=headers, json={
                            "provider": "gemini", "name": "tracking failure", "url": "https://example.invalid/v1",
                            "api_key": "third-provider-key-9876",
                        })
                        self.assertEqual(tracking_failure.status_code, 500)
                        self.assertEqual(FakeManagementClient.deleted_ids, ["tracking-fail"])
                        FakeManagementClient.next_created_id = "ollama-1"
                        ollama_created = await client.post("/api/omniroute/provider-connections", headers=headers, json={
                            "provider": "ollama-local", "name": "local test", "url": "http://127.0.0.1:11434/v1",
                        })
                        self.assertEqual(ollama_created.status_code, 200)
                        self.assertEqual(FakeManagementClient.created_payload["providerSpecificData"], {
                            "baseUrl": "http://127.0.0.1:11434/v1",
                        })
                        ollama_updated = await client.patch(
                            "/api/omniroute/provider-connections/ollama-1", headers=headers,
                            json={"url": "http://127.0.0.1:11435/v1"},
                        )
                        self.assertEqual(ollama_updated.status_code, 200)
                        self.assertEqual(FakeManagementClient.updated_payload["providerSpecificData"], {
                            "baseUrl": "http://127.0.0.1:11435/v1",
                        })
                        ollama_removed = await client.delete(
                            "/api/omniroute/provider-connections/ollama-1", headers=headers,
                        )
                        self.assertEqual(ollama_removed.status_code, 200)
                        FakeManagementClient.next_created_id = "kardo-1"
                        missing_key = await client.post("/api/omniroute/provider-connections", headers=headers, json={
                            "provider": "openai", "name": "no key", "url": "https://api.openai.com/v1",
                        })
                        whitespace_key = await client.post("/api/omniroute/provider-connections", headers=headers, json={
                            "provider": "openai", "name": "blank key", "url": "https://api.openai.com/v1",
                            "api_key": "   ",
                        })
                        unsafe_url = await client.post("/api/omniroute/provider-connections", headers=headers, json={
                            "provider": "openai", "name": "unsafe", "url": "http://example.invalid/v1",
                            "api_key": "synthetic-key",
                        })
                        self.assertEqual(missing_key.status_code, 422)
                        self.assertEqual(whitespace_key.status_code, 422)
                        self.assertEqual(unsafe_url.status_code, 422)
                        listed = await client.get("/api/omniroute/provider-connections", headers=headers)
                        self.assertEqual(listed.status_code, 200)
                        self.assertNotIn("fixture-provider-secret", listed.text)
                        self.assertNotIn("existing****key1", listed.text)
                        self.assertTrue(next(row for row in listed.json()["connections"] if row["id"] == "kardo-1")["managed_by_kardo"])
                        self.assertFalse(next(row for row in listed.json()["connections"] if row["id"] == "existing-1")["managed_by_kardo"])
                        denied = await client.delete("/api/omniroute/provider-connections/existing-1", headers=headers)
                        self.assertEqual(denied.status_code, 403)
                        adopted = await client.post("/api/omniroute/provider-connections/existing-1/adopt", headers=headers)
                        self.assertEqual(adopted.status_code, 200)
                        self.assertTrue(adopted.json()["connection"]["managed_by_kardo"])
                        adopted_delete = await client.delete("/api/omniroute/provider-connections/existing-1", headers=headers)
                        self.assertEqual(adopted_delete.status_code, 200)
                        tested = await client.post("/api/omniroute/provider-connections/kardo-1/test", headers=headers, json={})
                        self.assertEqual(tested.json(), {"success": True})
                        models = await client.get("/api/omniroute/provider-connections/kardo-1/models", headers=headers)
                        self.assertEqual(models.json(), {"models": ["model-a"]})
                        updated = await client.patch("/api/omniroute/provider-connections/kardo-1", headers=headers, json={"name": "renamed"})
                        self.assertEqual(updated.status_code, 200)
                        removed = await client.delete("/api/omniroute/provider-connections/kardo-1", headers=headers)
                        self.assertEqual(removed.status_code, 200)

    async def _exercise_omniroute_credential_api(self) -> None:
        from unittest.mock import patch

        from tests.test_credential_store import _TestProtector

        with tempfile.TemporaryDirectory() as temporary:
            database = Path(temporary) / "api.sqlite3"
            token = "omniroute-api-test-token"
            app = create_app(Settings(database_path=database, api_token=token))
            async with app.router.lifespan_context(app):
                store_path = Path(temporary) / "credentials" / "encrypted.bin"
                app.state.omniroute_credentials = CredentialStore(store_path, _TestProtector())
                transport = httpx.ASGITransport(app=app)
                async with httpx.AsyncClient(
                    transport=transport, base_url="http://127.0.0.1:49173"
                ) as client:
                    self.assertEqual(
                        (await client.put("/api/omniroute/credential", json={"credential": "fake"})).status_code,
                        401,
                    )
                    headers = {"Authorization": f"Bearer {token}"}
                    missing = await client.get("/api/omniroute/models", headers=headers)
                    self.assertEqual(missing.status_code, 401)
                    secret = "synthetic-omniroute-api-key"
                    saved = await client.put(
                        "/api/omniroute/credential", headers=headers,
                        json={"credential": secret},
                    )
                    self.assertEqual(saved.status_code, 200)
                    self.assertEqual(saved.json(), {"configured": True})
                    self.assertNotIn(secret.encode(), store_path.read_bytes())

                    class FakeOmniRouteClient:
                        def __init__(self, *, api_key: str) -> None:
                            self.api_key = api_key

                        def models(self) -> list[ModelInfo]:
                            if self.api_key != secret:
                                raise AssertionError("credential was not supplied to the adapter")
                            return [ModelInfo(
                                "discovered-model", "fixture", 8000, None,
                                frozenset({"tool_calling"}), frozenset(),
                            )]

                    with patch("kardo_backend.app.OmniRouteClient", FakeOmniRouteClient):
                        listed = await client.get("/api/omniroute/models", headers=headers)
                    self.assertEqual(listed.status_code, 200)
                    self.assertIn("discovered-model", listed.text)
                    self.assertNotIn(secret, listed.text)
                    with patch("kardo_backend.app.OmniRouteClient", FakeOmniRouteClient):
                        saved_profile = await client.put(
                            "/api/omniroute/profiles", headers=headers,
                            json={"name": "kardo-default", "preferred_model_ids": ["discovered-model"]},
                        )
                        profile = await client.get(
                            "/api/omniroute/profiles/kardo-default", headers=headers
                        )
                        selection = await client.get(
                            "/api/omniroute/profiles/kardo-default/selection", headers=headers
                        )
                        rejected = await client.put(
                            "/api/omniroute/profiles", headers=headers,
                            json={"name": "kardo-default", "preferred_model_ids": ["not-discovered"]},
                        )
                    self.assertEqual(saved_profile.status_code, 200)
                    self.assertEqual(profile.json()["preferred_model_ids"], ["discovered-model"])
                    self.assertEqual(selection.json()["model"]["id"], "discovered-model")
                    self.assertEqual(rejected.status_code, 422)
                    deleted = await client.delete("/api/omniroute/credential", headers=headers)
                    self.assertEqual(deleted.status_code, 200)
                    self.assertFalse(deleted.json()["configured"])


class ProcessLifecycleTests(unittest.TestCase):
    def test_backend_starts_on_loopback_and_stops(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            database = Path(temporary) / "lifecycle.sqlite3"
            token = "lifecycle-test-token"
            with socket.socket() as probe:
                probe.bind(("127.0.0.1", 0))
                port = probe.getsockname()[1]
            environment = os.environ.copy()
            environment["KARDO_DATABASE_PATH"] = str(database)
            environment["KARDO_API_TOKEN"] = token
            process = subprocess.Popen(
                [sys.executable, "-m", "kardo_backend", "--port", str(port)],
                cwd=Path(__file__).parents[1],
                env=environment,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
            )
            try:
                self.assertIsNotNone(process.stdout)
                ready = json.loads(process.stdout.readline())
                self.assertEqual(ready["event"], "ready")
                actual_port = int(ready["port"])
                self.assertGreater(actual_port, 0)
                unauthorized = urllib.request.Request(
                    f"http://127.0.0.1:{actual_port}/api/health"
                )
                with self.assertRaises(urllib.error.HTTPError) as error:
                    urllib.request.urlopen(unauthorized, timeout=2)
                self.assertEqual(error.exception.code, 401)
                authorized = urllib.request.Request(
                    f"http://127.0.0.1:{actual_port}/api/health",
                    headers={"Authorization": f"Bearer {token}"},
                )
                with urllib.request.urlopen(authorized, timeout=2) as response:
                    self.assertEqual(json.loads(response.read())["status"], "ok")
                self.assertIsNotNone(process.stdin)
                process.stdin.write("shutdown\n")
                process.stdin.flush()
                process.wait(timeout=5)
                self.assertEqual(process.returncode, 0)
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait(timeout=5)
                if process.stdin is not None:
                    process.stdin.close()
                if process.stdout is not None:
                    process.stdout.close()

    def test_backend_stops_when_supervisor_closes_stdin(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            environment = os.environ.copy()
            environment["KARDO_DATABASE_PATH"] = str(Path(temporary) / "stdin-eof.sqlite3")
            environment["KARDO_API_TOKEN"] = "stdin-eof-test-token"
            process = subprocess.Popen(
                [sys.executable, "-m", "kardo_backend", "--port", "0"],
                cwd=Path(__file__).parents[1],
                env=environment,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
            )
            try:
                self.assertIsNotNone(process.stdout)
                ready = json.loads(process.stdout.readline())
                self.assertEqual(ready["event"], "ready")
                self.assertIsNotNone(process.stdin)
                process.stdin.close()
                process.wait(timeout=5)
                self.assertEqual(process.returncode, 0)
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait(timeout=5)
                if process.stdout is not None:
                    process.stdout.close()


if __name__ == "__main__":
    unittest.main()

