from __future__ import annotations

import asyncio
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import httpx

from kardo_backend.app import create_app
from kardo_backend.config import Settings
from kardo_backend.github_copilot_sdk import (
    CopilotSDKError,
    GitHubCopilotSDK,
    PROBE_PROMPT,
    PROBE_REPLY,
    RUNTIME_OVERRIDE_ENV,
)


class FakeOAuth:
    def __init__(self) -> None:
        self.calls = 0

    def sdk_access_token(self) -> str:
        self.calls += 1
        return "gho_fixture-secret"


class FakeSession:
    def __init__(self, content: str = PROBE_REPLY) -> None:
        self.content = content
        self.prompt: str | None = None
        self.disconnected = False

    async def send_and_wait(self, prompt: str, *, timeout: float) -> object:
        self.prompt = prompt
        return SimpleNamespace(data=SimpleNamespace(content=self.content))

    async def disconnect(self) -> None:
        self.disconnected = True


class FakeClient:
    instances: list[FakeClient] = []

    def __init__(self, **kwargs: object) -> None:
        self.options = kwargs
        self.session = FakeSession()
        self.session_options: dict[str, object] | None = None
        self.started = False
        self.stopped = False
        FakeClient.instances.append(self)

    async def start(self) -> None:
        self.started = True

    async def create_session(self, **kwargs: object) -> FakeSession:
        self.session_options = kwargs
        return self.session

    async def stop(self) -> None:
        self.stopped = True


class GitHubCopilotSDKTests(unittest.TestCase):
    def setUp(self) -> None:
        FakeClient.instances.clear()
        self.saved_environment = {name: os.environ.get(name) for name in RUNTIME_OVERRIDE_ENV}
        for name in RUNTIME_OVERRIDE_ENV:
            os.environ.pop(name, None)

    def tearDown(self) -> None:
        for name, value in self.saved_environment.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value

    def test_probe_uses_explicit_oauth_token_empty_mode_and_no_tools(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            oauth = FakeOAuth()
            service = GitHubCopilotSDK(oauth, data_directory=Path(temporary), client_factory=FakeClient)
            result = asyncio.run(service.test_connection())

            self.assertEqual(result, {
                "connected": True,
                "provider": "github-copilot-sdk",
                "model": "auto",
                "tools_enabled": False,
            })
            self.assertEqual(oauth.calls, 1)
            client = FakeClient.instances[0]
            self.assertEqual(client.options["github_token"], "gho_fixture-secret")
            self.assertIs(client.options["use_logged_in_user"], False)
            self.assertEqual(client.options["mode"], "empty")
            self.assertEqual(client.session_options["available_tools"], [])
            self.assertIs(client.session_options["enable_session_store"], False)
            self.assertIs(client.session_options["enable_session_telemetry"], False)
            self.assertIs(client.session_options["enable_skills"], False)
            self.assertIs(client.session_options["enable_mcp_apps"], False)
            self.assertIs(client.session_options["enable_file_change_tracking"], False)
            self.assertEqual(client.session.prompt, PROBE_PROMPT)
            self.assertTrue(client.session.disconnected)
            self.assertTrue(client.stopped)
            self.assertFalse(list(Path(temporary).iterdir()))

    def test_runtime_override_fails_closed_before_reading_token(self) -> None:
        class TokenMustNotBeRead:
            def sdk_access_token(self) -> str:
                raise AssertionError("token read before runtime environment validation")

        with tempfile.TemporaryDirectory() as temporary:
            service = GitHubCopilotSDK(TokenMustNotBeRead(), data_directory=Path(temporary), client_factory=FakeClient)
            with patch.dict(os.environ, {"COPILOT_CLI_PATH": "untrusted.exe"}):
                with self.assertRaisesRegex(CopilotSDKError, "runtime_environment_conflict"):
                    asyncio.run(service.test_connection())
            self.assertEqual(FakeClient.instances, [])

    def test_unexpected_probe_content_is_not_returned(self) -> None:
        class WrongReplyClient(FakeClient):
            def __init__(self, **kwargs: object) -> None:
                super().__init__(**kwargs)
                self.session = FakeSession("private model output")

        with tempfile.TemporaryDirectory() as temporary:
            service = GitHubCopilotSDK(FakeOAuth(), data_directory=Path(temporary), client_factory=WrongReplyClient)
            with self.assertRaisesRegex(CopilotSDKError, "probe_unexpected_response") as caught:
                asyncio.run(service.test_connection())
            self.assertNotIn("private model output", str(caught.exception))

    def test_api_requires_local_auth_and_redacts_connection_token(self) -> None:
        asyncio.run(self._exercise_api())

    async def _exercise_api(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            token = "copilot-sdk-api-test-token"
            app = create_app(Settings(database_path=Path(temporary) / "kardo.sqlite3", api_token=token))
            async with app.router.lifespan_context(app):
                app.state.github_copilot_sdk = GitHubCopilotSDK(
                    FakeOAuth(), data_directory=Path(temporary), client_factory=FakeClient,
                )
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1",
                ) as client:
                    denied = await client.post("/api/copilot/sdk/test", json={})
                    self.assertEqual(denied.status_code, 401)
                    response = await client.post(
                        "/api/copilot/sdk/test",
                        headers={"Authorization": f"Bearer {token}"},
                        json={},
                    )
                    self.assertEqual(response.status_code, 200)
                    self.assertTrue(response.json()["connected"])
                    self.assertNotIn("gho_fixture-secret", response.text)


if __name__ == "__main__":
    unittest.main()