from __future__ import annotations

import json
import threading
import tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
import unittest
from unittest.mock import patch

from kardo_backend.database import migrate
from kardo_backend.omniroute import (
    ModelInfo,
    ModelRouter,
    OmniRouteClient,
    OmniRouteError,
    RoutingProfile,
    RoutingProfileStore,
)
from kardo_backend.pricing import (
    LUNA_BENCHMARK_VERSION,
    PRICE_SCHEDULE_VERSION,
    estimate_token_cost,
)


class _State:
    status = 200
    body: object = {}
    authorization: str | None = None
    path: str | None = None
    request_body: object = None
    idempotency_key: str | None = None
    response_headers: dict[str, str] = {}


class _Handler(BaseHTTPRequestHandler):
    def _send_json(self, payload: object) -> None:
        encoded = json.dumps(payload).encode()
        self.send_response(_State.status)
        self.send_header("Content-Type", "application/json")
        for key, value in _State.response_headers.items():
            self.send_header(key, value)
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def do_GET(self) -> None:
        _State.path = self.path
        _State.authorization = self.headers.get("Authorization")
        self._send_json(_State.body)

    def do_POST(self) -> None:
        _State.path = self.path
        _State.authorization = self.headers.get("Authorization")
        _State.idempotency_key = self.headers.get("Idempotency-Key")
        _State.request_body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self._send_json(_State.body)

    def do_PATCH(self) -> None:
        _State.path = self.path
        _State.authorization = self.headers.get("Authorization")
        _State.request_body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self._send_json(_State.body)

    def do_DELETE(self) -> None:
        _State.path = self.path
        _State.authorization = self.headers.get("Authorization")
        self._send_json(_State.body)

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
        _State.request_body = None
        _State.idempotency_key = None
        _State.response_headers = {}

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

    def test_loopback_health_bypasses_environment_proxy(self) -> None:
        _State.body = {"status": "healthy", "system": {"version": "fixture"}}
        proxy_environment = {
            "HTTP_PROXY": "http://127.0.0.1:1",
            "http_proxy": "http://127.0.0.1:1",
            "NO_PROXY": "",
            "no_proxy": "",
        }
        with patch.dict("os.environ", proxy_environment):
            client = OmniRouteClient(self.base, timeout_seconds=1)
            self.assertEqual(client.health()["status"], "healthy")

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

    def test_management_provider_listing_redacts_credentials_and_requires_management_key(self) -> None:
        with self.assertRaises(OmniRouteError) as missing:
            OmniRouteClient(self.base).list_provider_connections()
        self.assertEqual(missing.exception.code, "omniroute_management_token_required")

        _State.body = {"connections": [{
            "id": "conn-1", "provider": "openai", "name": "Kardo test",
            "url": "https://api.openai.com/v1", "isActive": True,
            "authType": "apikey", "apiKey": "must****cape", "accessToken": "also-secret",
            "refreshToken": "also-secret", "priority": 1, "testStatus": "untested",
        }]}
        rows = OmniRouteClient(
            self.base, management_token="test-management-key", timeout_seconds=1,
        ).list_provider_connections()
        self.assertEqual(rows[0]["id"], "conn-1")
        self.assertEqual(rows[0]["apiKey"], "must****cape")
        self.assertEqual(rows[0]["authType"], "apikey")
        self.assertNotIn("accessToken", rows[0])
        self.assertEqual(_State.authorization, "Bearer test-management-key")
        self.assertEqual(_State.path, "/api/providers")

        _State.body = {"connections": [{
            "id": "conn-raw", "provider": "openai", "apiKey": "must-not-escape",
        }]}
        with self.assertRaises(OmniRouteError) as unmasked:
            OmniRouteClient(
                self.base, management_token="test-management-key", timeout_seconds=1,
            ).list_provider_connections()
        self.assertEqual(unmasked.exception.code, "omniroute_provider_key_mask_invalid")
        self.assertNotIn("must-not-escape", str(unmasked.exception))

    def test_management_create_update_and_delete_use_scoped_routes(self) -> None:
        client = OmniRouteClient(self.base, management_token="fixture-write-token", timeout_seconds=1)
        _State.body = {"id": "conn-created", "provider": "openai", "name": "Account"}
        created = client.create_provider_connection({
            "provider": "openai", "name": "Account", "url": "https://api.openai.com/v1",
            "apiKey": "synthetic-provider-key",
        })
        self.assertEqual(created["id"], "conn-created")
        self.assertEqual(_State.request_body["apiKey"], "synthetic-provider-key")
        self.assertNotIn("apiKey", created)

        _State.body = {"id": "conn-created", "provider": "openai", "authType": "apikey", "name": "Renamed", "apiKey": "hidden****oken"}
        updated = client.update_provider_connection("conn-created", {"name": "Renamed"})
        self.assertEqual(updated["name"], "Renamed")
        self.assertNotIn("apiKey", updated)
        self.assertEqual(_State.path, "/api/providers/conn-created")

        _State.body = {"deleted": True}
        client.delete_provider_connection("conn-created")
        self.assertEqual(_State.path, "/api/providers/conn-created")
        self.assertEqual(_State.authorization, "Bearer fixture-write-token")

    def test_management_authorization_errors_do_not_expose_response_body_or_token(self) -> None:
        secret = "fixture-management-secret"
        _State.status = 403
        _State.body = {"error": secret, "detail": "provider-key-secret"}
        client = OmniRouteClient(self.base, management_token=secret, timeout_seconds=1)
        with self.assertRaises(OmniRouteError) as denied:
            client.list_provider_connections()
        self.assertEqual(denied.exception.code, "omniroute_management_auth_required")
        self.assertNotIn(secret, str(denied.exception))
        self.assertNotIn("provider-key-secret", str(denied.exception))

    def test_provider_connection_test_maps_valid_and_keeps_response_allowlist(self) -> None:
        secret = "provider-response-secret"
        _State.body = {
            "valid": True,
            "latencyMs": 31,
            "diagnosis": {"source": "upstream", "details": secret},
            "error": secret,
        }
        client = OmniRouteClient(
            self.base, management_token="fixture-write-token", timeout_seconds=1,
        )

        result = client.test_provider_connection("conn-test")

        self.assertEqual(result, {"success": True, "latencyMs": 31})
        self.assertEqual(_State.path, "/api/providers/conn-test/test")
        self.assertEqual(_State.request_body, {})
        self.assertNotIn(secret, json.dumps(result))

        _State.body = {"valid": False, "latencyMs": 12, "diagnosis": {"details": secret}}
        self.assertEqual(
            client.test_provider_connection("conn-test"),
            {"success": False, "latencyMs": 12},
        )

    def test_completion_reconciles_verified_route_headers_and_body_usage(self) -> None:
        _State.body = {
            "model": "provider/model-alias",
            "choices": [{"message": {"role": "assistant", "content": "Done"}}],
            "usage": {"prompt_tokens": 0, "completion_tokens": 7, "total_tokens": 7},
        }
        _State.response_headers = {
            "X-OmniRoute-Model": "provider/actual-model",
            "X-OmniRoute-Provider": "actual-provider",
            "X-OmniRoute-Tokens-In": "4",
            "X-OmniRoute-Tokens-Out": "8",
            "X-OmniRoute-Response-Cost": "0.0012500000",
            "X-OmniRoute-Request-Id": "req-123",
            "X-OmniRoute-Decision": "strategy=single; provider=actual-provider; latency_ms=25",
        }
        completion = OmniRouteClient(
            self.base, api_key="test-inference-key", timeout_seconds=1,
        ).chat_completion(
            "profile/model", [{"role": "user", "content": "task prompt"}],
            max_tokens=64, idempotency_key="task-run-1",
        )
        self.assertEqual(completion.content, "Done")
        self.assertEqual(completion.model, "provider/actual-model")
        self.assertEqual(completion.provider, "actual-provider")
        # Body usage is authoritative, including a legitimate zero count.
        self.assertEqual(completion.input_tokens, 0)
        self.assertEqual(completion.output_tokens, 7)
        self.assertEqual(completion.total_tokens, 7)
        self.assertEqual(completion.cost_usd, "0.0012500000")
        self.assertEqual(completion.cost_status, "reported")
        self.assertEqual(completion.request_id, "req-123")
        self.assertEqual(_State.path, "/v1/chat/completions")
        self.assertEqual(_State.authorization, "Bearer test-inference-key")
        self.assertEqual(_State.idempotency_key, "task-run-1")
        self.assertEqual(_State.request_body["model"], "profile/model")
        self.assertFalse(_State.request_body["stream"])

    def test_completion_forwards_json_object_response_format(self) -> None:
        _State.body = {
            "choices": [{"message": {"role": "assistant", "content": "{}"}}],
        }
        OmniRouteClient(self.base, api_key="test-inference-key", timeout_seconds=1).chat_completion(
            "local/model", [{"role": "user", "content": "plan"}],
            response_format={"type": "json_object"},
        )
        self.assertEqual(_State.request_body["response_format"], {"type": "json_object"})

    def test_completion_marks_missing_and_unpriced_telemetry_unknown(self) -> None:
        _State.body = {
            "choices": [{"message": {"role": "assistant", "content": "OK"}}],
        }
        _State.response_headers = {
            "X-OmniRoute-Decision": "strategy=single; provider=routed-provider; latency_ms=10",
            "X-OmniRoute-Response-Cost": "0",
        }
        completion = OmniRouteClient(
            self.base, api_key="test-inference-key", timeout_seconds=1,
        ).chat_completion("requested/model", [{"role": "user", "content": "hello"}])
        self.assertEqual(completion.model, "UNKNOWN")
        self.assertEqual(completion.provider, "routed-provider")
        self.assertIsNone(completion.input_tokens)
        self.assertIsNone(completion.output_tokens)
        self.assertEqual(completion.cost_status, "free_or_unpriced")

    def test_openai_tariff_estimate_is_separate_from_reported_cost(self) -> None:
        _State.body = {
            "choices": [{"message": {"role": "assistant", "content": "OK"}}],
            "usage": {"prompt_tokens": 100, "completion_tokens": 20, "total_tokens": 120},
        }
        _State.response_headers = {
            "X-OmniRoute-Model": "openai/gpt-6-luna",
            "X-OmniRoute-Provider": "openai",
        }
        completion = OmniRouteClient(
            self.base, api_key="test-inference-key", timeout_seconds=1,
        ).chat_completion("profile/luna", [{"role": "user", "content": "hello"}])
        self.assertIsNone(completion.cost_usd)
        self.assertEqual(completion.cost_status, "UNKNOWN")
        self.assertEqual(completion.estimated_cost_usd, "0.000020000000")
        self.assertEqual(completion.price_schedule_version, PRICE_SCHEDULE_VERSION)
        self.assertEqual(completion.estimated_cost_basis, "official_openai_model_rate_uncached_input")

    def test_other_models_use_luna_rates_as_explicit_benchmark(self) -> None:
        estimate, version, basis = estimate_token_cost("ollama", "qwen2.5:1.5b", 100, 20)
        self.assertEqual(estimate, "0.000020000000")
        self.assertEqual(version, LUNA_BENCHMARK_VERSION)
        self.assertEqual(basis, "gpt_6_luna_reference_uncached_input")

    def test_tariff_estimate_refuses_unknown_models_and_incomplete_usage(self) -> None:
        self.assertEqual(estimate_token_cost("openai", "UNKNOWN", 100, 20), (None, None, None))
        self.assertEqual(estimate_token_cost("openai", None, 100, 20), (None, None, None))
        self.assertEqual(estimate_token_cost("openai", "gpt-6-luna", None, 20), (None, None, None))
        self.assertEqual(estimate_token_cost("openai", "gpt-6-luna", 272001, 20), (None, None, None))

    def test_published_gpt6_standard_unit_rates(self) -> None:
        expected = {
            "gpt-6-luna": "0.060000000000",
            "gpt-6.1-terra": "0.600000000000",
            "gpt-6.1-sol": "1.200000000000",
            "gpt-6-astra": "6.000000000000",
        }
        for model, total_usd in expected.items():
            with self.subTest(model=model):
                estimate, version, basis = estimate_token_cost("openai", model, 100_000, 100_000)
                self.assertEqual(estimate, total_usd)
                self.assertEqual(version, PRICE_SCHEDULE_VERSION)
                self.assertEqual(basis, "official_openai_model_rate_uncached_input")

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
            ModelInfo("ollama/qwen2.5:1.5b", "ollama-local", 1000, None, frozenset(), frozenset()),
        ]
        router = ModelRouter()
        self.assertEqual(router.select(RoutingProfile("kardo-default", ("missing", "a")), catalog).id, "a")
        self.assertEqual(router.select(RoutingProfile("kardo-planner", ("b",), "medium"), catalog).id, "b")
        self.assertEqual(router.select(RoutingProfile("kardo-local", ("local",)), catalog).id, "local")
        self.assertEqual(
            router.select(RoutingProfile("kardo-local", ("ollama/qwen2.5:1.5b",)), catalog).id,
            "ollama/qwen2.5:1.5b",
        )
        with self.assertRaises(OmniRouteError):
            router.select(RoutingProfile("kardo-planner", ("b",), "high"), catalog)
        with self.assertRaises(OmniRouteError):
            router.select(RoutingProfile("kardo-default", ("missing",)), catalog)

    def test_deterministic_profile_selection_does_not_call_classifier_or_provider(self) -> None:
        catalog = [ModelInfo("known", "provider", 1000, None, frozenset({"tool_calling"}), frozenset())]
        with patch("kardo_backend.omniroute.build_opener", side_effect=AssertionError("unexpected network call")) as request:
            model = ModelRouter().select(RoutingProfile("kardo-default", ("known",)), catalog)
        self.assertEqual(model.id, "known")
        request.assert_not_called()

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

    def test_profile_store_accepts_omniroute_ollama_local_provider_id(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            database = Path(folder) / "kardo.sqlite3"
            migrate(database)
            model = ModelInfo(
                "ollama/qwen2.5:1.5b", "ollama-local", 1000, None, frozenset(), frozenset()
            )
            store = RoutingProfileStore(database)
            store.save(RoutingProfile("kardo-local", (model.id,)), catalog=[model])
            self.assertEqual(store.get("kardo-local").preferred_model_ids, (model.id,))


if __name__ == "__main__":
    unittest.main()
