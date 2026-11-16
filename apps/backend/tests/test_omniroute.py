from __future__ import annotations

import json
import threading
import tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
import unittest

from kardo_backend.database import migrate
from kardo_backend.omniroute import (
    ModelInfo,
    ModelRouter,
    OmniRouteClient,
    OmniRouteError,
    RoutingProfile,
    RoutingProfileStore,
)


class _State:
    status = 200
    body: object = {}
    authorization: str | None = None
    path: str | None = None


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        _State.path = self.path
        _State.authorization = self.headers.get("Authorization")
        payload = json.dumps(_State.body).encode()
        self.send_response(_State.status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *_args: object) -> None:
        pass


class OmniRouteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def setUp(self) -> None:
        _State.status = 200
        _State.body = {}
        _State.authorization = None
        _State.path = None

    def test_rejects_non_loopback_and_credential_url(self) -> None:
        for url in ("https://127.0.0.1:20128", "http://example.com", "http://user:pass@127.0.0.1"):
            with self.subTest(url=url), self.assertRaises(OmniRouteError):
                OmniRouteClient(url)

    def test_health_and_model_catalog_are_read_only_and_authenticated(self) -> None:
        _State.body = {"status": "healthy", "system": {"version": "3.8.53"}}
        client = OmniRouteClient(self.base, api_key="test-inference-key", timeout_seconds=1)
        health = client.health()
        self.assertEqual(health["status"], "healthy")
        self.assertEqual(health["version"], "3.8.53")
        self.assertTrue(health["model_catalog_available"])

        _State.body = {"data": [{
            "id": "verified:tool-model", "owned_by": "provider-x",
            "context_length": 32000, "capabilities": ["tool_calling"],
            "supported_reasoning_efforts": ["medium"],
        }]}
        models = client.models(["tool_calling"])
        self.assertEqual([model.id for model in models], ["verified:tool-model"])
        self.assertEqual(_State.authorization, "Bearer test-inference-key")
        query = parse_qs(urlsplit(_State.path or "").query)
        self.assertEqual(query["kind"], ["chat"])
        self.assertEqual(query["capability"], ["tool_calling"])
        self.assertEqual(query["prefix"], ["alias"])

    def test_auth_error_is_redacted_and_no_key_is_explicit(self) -> None:
        with self.assertRaises(OmniRouteError) as missing:
            OmniRouteClient(self.base).models()
        self.assertEqual(missing.exception.code, "omniroute_api_key_required")
        _State.status = 401
        _State.body = {"error": "do not expose"}
        secret = "private-inference-key"
        with self.assertRaises(OmniRouteError) as denied:
            OmniRouteClient(self.base, api_key=secret).models()
        self.assertEqual(denied.exception.code, "omniroute_auth_required")
        self.assertNotIn(secret, str(denied.exception))

    def test_service_down_and_restarted(self) -> None:
        first = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        port = first.server_port
        first_thread = threading.Thread(target=first.serve_forever, daemon=True)
        first_thread.start()
        first.shutdown()
        first.server_close()
        first_thread.join(timeout=2)
        client = OmniRouteClient(f"http://127.0.0.1:{port}", timeout_seconds=0.2)
        with self.assertRaises(OmniRouteError) as unavailable:
            client.health()
        self.assertEqual(unavailable.exception.code, "omniroute_unavailable")

        second = ThreadingHTTPServer(("127.0.0.1", port), _Handler)
        thread = threading.Thread(target=second.serve_forever, daemon=True)
        thread.start()
        try:
            _State.body = {"status": "healthy", "system": {"version": "fixture"}}
            self.assertEqual(client.health()["status"], "healthy")
        finally:
            second.shutdown()
            second.server_close()
            thread.join(timeout=2)

    def test_router_only_uses_discovered_capable_ids_and_supported_effort(self) -> None:
        catalog = [
            ModelInfo("a", "provider", 1000, None, frozenset({"tool_calling"}), frozenset()),
            ModelInfo("b", "provider", 1000, None, frozenset({"reasoning"}), frozenset({"medium"})),
            ModelInfo("local", "ollama", 1000, None, frozenset(), frozenset()),
        ]
        router = ModelRouter()
        self.assertEqual(router.select(RoutingProfile("kardo-default", ("missing", "a")), catalog).id, "a")
        self.assertEqual(router.select(RoutingProfile("kardo-planner", ("b",), "medium"), catalog).id, "b")
        self.assertEqual(router.select(RoutingProfile("kardo-local", ("local",)), catalog).id, "local")
        with self.assertRaises(OmniRouteError):
            router.select(RoutingProfile("kardo-planner", ("b",), "high"), catalog)
        with self.assertRaises(OmniRouteError):
            router.select(RoutingProfile("kardo-default", ("missing",)), catalog)

    def test_profile_store_rejects_stale_or_unsupported_models(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            database = Path(folder) / "kardo.sqlite3"
            migrate(database)
            store = RoutingProfileStore(database)
            model = ModelInfo("known", "provider", 500, None, frozenset({"tool_calling"}), frozenset())
            store.save(RoutingProfile("kardo-default", ("known",)), catalog=[model])
            self.assertEqual(store.get("kardo-default").preferred_model_ids, ("known",))
            with self.assertRaises(OmniRouteError):
                store.save(RoutingProfile("kardo-default", ("stale",)), catalog=[model])
            with self.assertRaises(OmniRouteError):
                store.save(RoutingProfile("unknown", ("known",)), catalog=[model])


if __name__ == "__main__":
    unittest.main()
