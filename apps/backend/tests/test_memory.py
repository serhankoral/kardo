from __future__ import annotations

import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

from kardo_backend.app import create_app
from kardo_backend.config import Settings
from kardo_backend.database import migrate
from kardo_backend.memory import MemoryError, MemoryService, parse_markdown, render_markdown
from kardo_backend.mem0_client import Mem0Client, Mem0Error


class _Response:
    def __init__(self, value: dict[str, object]) -> None:
        self.payload = json.dumps(value).encode()

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self, size: int = -1) -> bytes:
        return self.payload[:size]


class MemoryServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.database = self.root / "memory.sqlite3"
        migrate(self.database)
        self.service = MemoryService(self.database, clock=lambda: 1_800_000_000)

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def save(self, scope_type: str, scope_id: str, content: str) -> dict[str, object]:
        return self.service.save(scope_type=scope_type, scope_id=scope_id, content=content,
                                 provenance="user-confirmed", consent=True)

    def test_scope_isolation_and_adaptive_relevance_limits(self) -> None:
        self.save("global", "global", "Rust formatting convention uses cargo fmt.")
        self.save("preferences", "default", "Prefer concise release notes.")
        self.save("project", "alpha", "KARDO backend uses SQLite WAL migrations.")
        self.save("project", "beta", "KARDO backend for unrelated beta project.")
        self.save("agent", "reviewer", "Review security boundaries before approval.")

        simple = self.service.search("KARDO backend SQLite", scope_type="project", scope_id="alpha")
        self.assertEqual([item["scope_id"] for item in simple], ["alpha"])
        self.assertLessEqual(len(simple), 3)
        complex_results = self.service.search(
            "KARDO backend SQLite Rust", scope_type="project", scope_id="alpha", complexity="complex"
        )
        self.assertIn("global", [item["scope_id"] for item in complex_results])
        self.assertNotIn("beta", [item["scope_id"] for item in complex_results])
        self.assertTrue(all("provenance" in item and "score" in item for item in complex_results))

    def test_consent_required_and_secret_values_redacted(self) -> None:
        with self.assertRaisesRegex(MemoryError, "memory_consent_required"):
            self.service.save(scope_type="project", scope_id="alpha", content="remember",
                              provenance="user", consent=False)
        item = self.save("project", "alpha", "Use key sk-live-secret-123456 only in tests")
        self.assertNotIn("sk-live-secret-123456", item["content"])

    def test_retrieval_is_bounded_by_total_context_size(self) -> None:
        for index in range(8):
            self.save("project", "bounded", f"sqlite {index} " + ("context " * 400))
        results = self.service.search("sqlite", scope_type="project", scope_id="bounded", complexity="complex")
        self.assertLessEqual(len(results), 8)
        self.assertLessEqual(sum(len(str(item["content"])) for item in results), 6000)

    def test_markdown_round_trip_and_explicit_non_overwriting_vault_export(self) -> None:
        vault = self.root / "vault"
        vault.mkdir()
        (vault / "existing.md").write_text("leave me alone", encoding="utf-8")
        item = self.save("project", "alpha", "SQLite WAL is enabled.\nKeep this note.")
        markdown = render_markdown(item)
        decoded = parse_markdown(markdown)
        self.assertEqual(decoded["content"], item["content"])
        self.assertEqual(decoded["scope_id"], "alpha")
        self.assertEqual(list(vault.iterdir()), [vault / "existing.md"])

        self.service.set_vault(vault)
        exported = Path(self.service.export_markdown(str(item["memory_id"])))
        self.assertTrue(exported.is_relative_to(vault.resolve()))
        self.assertEqual(parse_markdown(exported.read_text(encoding="utf-8"))["content"], item["content"])
        self.assertEqual((vault / "existing.md").read_text(encoding="utf-8"), "leave me alone")
        with self.assertRaisesRegex(MemoryError, "obsidian_export_exists"):
            self.service.export_markdown(str(item["memory_id"]))

    def test_vault_path_must_exist_and_be_a_directory(self) -> None:
        with self.assertRaisesRegex(MemoryError, "obsidian_vault_not_found"):
            self.service.set_vault(self.root / "missing")
        file_path = self.root / "not-a-vault"
        file_path.write_text("file", encoding="utf-8")
        with self.assertRaisesRegex(MemoryError, "obsidian_vault_not_directory"):
            self.service.set_vault(file_path)

    def test_mem0_scope_id_is_stable_and_does_not_expose_project_name(self) -> None:
        left = self.service.mem0_scope_id("project", "confidential-project")
        self.assertEqual(left, self.service.mem0_scope_id("project", "confidential-project"))
        self.assertNotIn("confidential-project", left)


class MemoryApiTests(unittest.TestCase):
    def test_memory_is_optional_when_mem0_is_unavailable(self) -> None:
        asyncio.run(self._exercise_api())

    async def _exercise_api(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            token = "memory-api-test-token"
            database = Path(temporary) / "api.sqlite3"
            app = create_app(Settings(database_path=database, api_token=token))
            async with app.router.lifespan_context(app):
                transport = httpx.ASGITransport(app=app)
                async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1") as client:
                    headers = {"Authorization": f"Bearer {token}"}
                    stored = await client.post("/api/memory", headers=headers, json={
                        "scope_type": "project", "scope_id": "demo", "content": "Local SQLite memory",
                        "provenance": "user", "consent": True,
                    })
                    results = await client.post("/api/memory/search", headers=headers, json={
                        "query": "SQLite memory", "scope_type": "project", "scope_id": "demo",
                    })
            self.assertEqual(stored.status_code, 200)
            self.assertEqual(results.status_code, 200)
            self.assertEqual(results.json()["source"], "sqlite")
            self.assertEqual(results.json()["mem0"], "not_configured")
            self.assertTrue(results.json()["items"])

    def test_mem0_requires_explicit_remote_consent_and_configured_credential(self) -> None:
        asyncio.run(self._exercise_mem0_api())

    async def _exercise_mem0_api(self) -> None:
        from tests.test_credential_store import _TestProtector
        from kardo_backend.credential_store import CredentialStore

        with tempfile.TemporaryDirectory() as temporary:
            token = "mem0-api-test-token"
            app = create_app(Settings(database_path=Path(temporary) / "api.sqlite3", api_token=token))
            async with app.router.lifespan_context(app):
                app.state.mem0_credentials = CredentialStore(
                    Path(temporary) / "mem0.cred", _TestProtector()
                )
                transport = httpx.ASGITransport(app=app)
                async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1") as client:
                    headers = {"Authorization": f"Bearer {token}"}
                    denied = await client.post("/api/memory/mem0/search", headers=headers, json={
                        "query": "project note", "scope_type": "project", "scope_id": "private",
                        "consent_to_remote": False,
                    })
                    self.assertEqual(denied.status_code, 422)
                    self.assertEqual((await client.get("/api/memory/mem0/status", headers=headers)).json(),
                                     {"configured": False})
                    app.state.mem0_credentials.save("test-mem0-key")
                    with patch("kardo_backend.app.Mem0Client.search", return_value=[{"memory": "found"}]) as search:
                        result = await client.post("/api/memory/mem0/search", headers=headers, json={
                            "query": "project note", "scope_type": "project", "scope_id": "private",
                            "consent_to_remote": True,
                        })
                    self.assertEqual(result.json()["source"], "mem0")
                    self.assertTrue(result.json()["query_sent_remotely"])
                    self.assertNotIn("private", search.call_args.kwargs["user_id"])


class Mem0ClientTests(unittest.TestCase):
    def test_query_is_scoped_and_remote_response_is_bounded(self) -> None:
        client = Mem0Client("synthetic-mem0-key")
        body = {"results": [
            {"memory": "x" * 5000, "score": 0.9},
            {"memory": "second", "score": 0.8},
        ]}
        with patch("kardo_backend.mem0_client.urlopen", return_value=_Response(body)) as request:
            results = client.search("query", user_id="kardo:project:hash", consent=True)
        self.assertEqual(len(results), 2)
        self.assertLessEqual(sum(len(item["memory"]) for item in results), client.MAX_RESULT_CHARS)
        request_body = json.loads(request.call_args.args[0].data)
        self.assertEqual(request_body["filters"]["user_id"], "kardo:project:hash")
        self.assertEqual(request.call_args.args[0].full_url, client.URL)

    def test_no_consent_never_sends_request(self) -> None:
        with patch("kardo_backend.mem0_client.urlopen") as request:
            with self.assertRaisesRegex(Mem0Error, "mem0_remote_consent_required"):
                Mem0Client("synthetic-key").search("query", user_id="scope", consent=False)
        request.assert_not_called()


if __name__ == "__main__":
    unittest.main()
