from __future__ import annotations

import json
import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

from kardo_backend.app import create_app
from kardo_backend.config import Settings
from kardo_backend.local_agent import LocalAgentError, OllamaLocalClient


class _Response:
    def __init__(self, value: dict[str, object]) -> None:
        self.payload = json.dumps(value).encode()

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self, size: int = -1) -> bytes:
        return self.payload[:size]


class OllamaLocalClientTests(unittest.TestCase):
    def test_missing_service_and_timeout_degrade_without_fallback(self) -> None:
        client = OllamaLocalClient()
        with patch("kardo_backend.local_agent.urlopen", side_effect=TimeoutError):
            with self.assertRaisesRegex(LocalAgentError, "local_service_unavailable"):
                client.status()
        with patch("kardo_backend.local_agent.urlopen", side_effect=OSError("offline")):
            with self.assertRaisesRegex(LocalAgentError, "local_service_unavailable"):
                client.status()

    def test_qwen_unavailable_is_reported_without_substitute(self) -> None:
        client = OllamaLocalClient()
        responses = [
            _Response({"version": "fixture"}),
            _Response({"models": [{"name": "llama:latest", "details": {"family": "llama"}}]}),
        ]
        with patch("kardo_backend.local_agent.urlopen", side_effect=responses):
            status = client.status()
        self.assertFalse(status["qwen_available"])
        self.assertEqual(status["qwen_models"], [])

    def test_generation_is_explicit_local_and_output_is_bounded(self) -> None:
        client = OllamaLocalClient()
        responses = [
            _Response({"models": [{"name": "qwen2.5:1.5b", "details": {"family": "qwen2"}}]}),
            _Response({"response": "x" * (client.MAX_OUTPUT_CHARS + 5), "eval_count": 900}),
        ]
        with patch("kardo_backend.local_agent.urlopen", side_effect=responses) as request:
            result = client.generate("qwen2.5:1.5b", "local-only prompt", max_output_tokens=8)
        self.assertEqual(result["model"], "qwen2.5:1.5b")
        self.assertEqual(len(result["response"]), client.MAX_OUTPUT_CHARS)
        self.assertTrue(result["truncated"])
        self.assertTrue(all(call.args[0].full_url.startswith("http://127.0.0.1:11434/") for call in request.call_args_list))
        body = json.loads(request.call_args_list[1].args[0].data)
        self.assertEqual(body["options"]["num_predict"], 8)
        self.assertFalse(body["stream"])

    def test_unavailable_model_and_remote_endpoint_are_rejected(self) -> None:
        with self.assertRaisesRegex(LocalAgentError, "local_endpoint_must_be_loopback_http"):
            OllamaLocalClient("http://example.com:11434")
        with patch("kardo_backend.local_agent.urlopen", return_value=_Response({"models": []})):
            with self.assertRaisesRegex(LocalAgentError, "local_model_unavailable"):
                OllamaLocalClient().generate("qwen2.5:1.5b", "local-only")


class LocalAgentApiTests(unittest.TestCase):
    def test_local_routes_are_authenticated_and_errors_do_not_fallback(self) -> None:
        asyncio.run(self._exercise_api())

    async def _exercise_api(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            token = "local-api-test-token"
            app = create_app(Settings(database_path=Path(temporary) / "api.sqlite3", api_token=token))

            class FakeClient:
                def status(self):
                    return {"status": "healthy", "version": "fixture", "models": [],
                            "qwen_models": [], "qwen_available": False}

                def generate(self, model: str, prompt: str, *, max_output_tokens: int):
                    if model == "missing":
                        raise LocalAgentError("local_model_unavailable", status_code=422)
                    return {"model": model, "response": "local", "truncated": False,
                            "reported_output_tokens": 1}

            async with app.router.lifespan_context(app):
                transport = httpx.ASGITransport(app=app)
                async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1") as client:
                    self.assertEqual((await client.get("/api/local/status")).status_code, 401)
                    headers = {"Authorization": f"Bearer {token}"}
                    with patch("kardo_backend.app.OllamaLocalClient", FakeClient):
                        status = await client.get("/api/local/status", headers=headers)
                        response = await client.post("/api/local/generate", headers=headers,
                            json={"model": "qwen2.5:1.5b", "prompt": "local only"})
                        unavailable = await client.post("/api/local/generate", headers=headers,
                            json={"model": "missing", "prompt": "local only"})
                    self.assertFalse(status.json()["qwen_available"])
                    self.assertEqual(response.json()["response"], "local")
                    self.assertEqual(unavailable.status_code, 422)
                    self.assertEqual(unavailable.json()["detail"], "local_model_unavailable")


if __name__ == "__main__":
    unittest.main()
