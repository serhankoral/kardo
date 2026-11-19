from __future__ import annotations

import asyncio
import tempfile
import unittest
from pathlib import Path
from urllib.parse import parse_qs

import httpx

from kardo_backend.credential_store import CredentialStore
from kardo_backend.app import create_app
from kardo_backend.config import Settings
from kardo_backend.database import migrate
from kardo_backend.github_copilot_oauth import (
    CopilotOAuthError,
    GitHubCopilotOAuth,
    OAUTH_SCOPE,
)


class TestProtector:
    def protect(self, plaintext: bytes) -> bytes:
        return bytes(value ^ 0xAA for value in plaintext)

    def unprotect(self, ciphertext: bytes) -> bytes:
        return bytes(value ^ 0xAA for value in ciphertext)


class GitHubCopilotOAuthTests(unittest.TestCase):
    def test_device_flow_keeps_secrets_out_of_status_and_disconnects(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            database = root / "kardo.sqlite3"
            migrate(database)
            token_path = root / "credentials" / "github-copilot.dpapi"
            store = CredentialStore(token_path, TestProtector())
            now = [1_000.0]
            poll_count = [0]

            def handler(request: httpx.Request) -> httpx.Response:
                if request.url == httpx.URL("https://github.com/login/device/code"):
                    self.assertEqual(parse_qs(request.content.decode()), {
                        "client_id": ["A" * 20], "scope": [OAUTH_SCOPE],
                    })
                    return httpx.Response(200, json={
                        "device_code": "D" * 40, "user_code": "ABCD-EFGH",
                        "verification_uri": "https://github.com/login/device",
                        "expires_in": 600, "interval": 5,
                    }, request=request)
                if request.url == httpx.URL("https://api.github.com/user"):
                    return httpx.Response(200, json={"id": 42, "login": "kardo-test"}, request=request)
                self.assertEqual(request.url, httpx.URL("https://github.com/login/oauth/access_token"))
                data = parse_qs(request.content.decode())
                if data.get("grant_type") == ["refresh_token"]:
                    self.assertEqual(data["client_id"], ["A" * 20])
                    self.assertEqual(data["refresh_token"], ["ghr_test-refresh"])
                    return httpx.Response(200, json={
                        "access_token": "gho_refreshed-access", "refresh_token": "ghr_refreshed-refresh",
                        "expires_in": 28_800, "refresh_token_expires_in": 15_897_600,
                        "scope": "read:user,offline_access",
                    }, request=request)
                self.assertEqual(data["device_code"], ["D" * 40])
                poll_count[0] += 1
                if poll_count[0] == 1:
                    return httpx.Response(200, json={"error": "authorization_pending"}, request=request)
                if poll_count[0] == 2:
                    return httpx.Response(200, json={"error": "slow_down"}, request=request)
                return httpx.Response(200, json={
                    "access_token": "gho_test-access", "refresh_token": "ghr_test-refresh",
                    "expires_in": 28_800, "refresh_token_expires_in": 15_897_600,
                    "scope": "read:user,offline_access", "token_type": "bearer",
                }, request=request)

            connector = GitHubCopilotOAuth(
                database, store,
                client_factory=lambda **kwargs: httpx.Client(transport=httpx.MockTransport(handler), **kwargs),
                clock=lambda: now[0],
            )
            self.assertFalse(connector.status()["configured"])
            with self.assertRaisesRegex(CopilotOAuthError, "client_id_invalid"):
                connector.configure("invalid")
            connector.configure("A" * 20)
            self.assertTrue(connector.status()["configured"])
            flow = connector.begin()
            self.assertEqual(flow["verification_uri"], "https://github.com/login/device")
            self.assertEqual(connector.poll(), {"status": "pending", "interval": 5})
            self.assertEqual(poll_count[0], 0)
            now[0] += 5
            self.assertEqual(connector.poll(), {"status": "pending", "interval": 5})
            now[0] += 5
            self.assertEqual(connector.poll(), {"status": "pending", "interval": 10})
            now[0] += 10
            self.assertEqual(connector.poll(), {"status": "connected"})
            self.assertTrue(connector.status()["authorized"])
            self.assertFalse(connector.status()["pending"])
            self.assertEqual(connector.sdk_access_token(), "gho_test-access")
            stored_bytes = token_path.read_bytes()
            self.assertNotIn(b"gho_test-access", stored_bytes)
            self.assertNotIn(b"ghr_test-refresh", stored_bytes)
            self.assertNotIn("gho_test-access", str(connector.status()))
            self.assertNotIn("ghr_test-refresh", str(connector.status()))
            now[0] += 28_801
            self.assertEqual(connector.sdk_access_token(), "gho_refreshed-access")
            self.assertEqual(connector.status()["account_login"], "kardo-test")
            now[0] += 15_897_601
            self.assertFalse(connector.status()["authorized"])
            with self.assertRaisesRegex(CopilotOAuthError, "reauthorization_required"):
                connector.sdk_access_token()
            self.assertEqual(connector.disconnect(), {"configured": False, "authorized": False})
            self.assertFalse(store.configured())
            self.assertFalse(connector.status()["configured"])

    def test_authenticated_api_never_returns_token_values(self) -> None:
        asyncio.run(self._exercise_api())

    async def _exercise_api(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            token = "local-api-test-token"
            app = create_app(Settings(database_path=root / "kardo.sqlite3", api_token=token))
            async with app.router.lifespan_context(app):
                now = [1_000.0]

                def handler(request: httpx.Request) -> httpx.Response:
                    if request.url == httpx.URL("https://github.com/login/device/code"):
                        return httpx.Response(200, json={
                            "device_code": "D" * 40, "user_code": "ABCD-EFGH",
                            "verification_uri": "https://github.com/login/device",
                            "expires_in": 600, "interval": 5,
                        }, request=request)
                    if request.url == httpx.URL("https://api.github.com/user"):
                        return httpx.Response(200, json={"id": 7, "login": "fixture-user"}, request=request)
                    return httpx.Response(200, json={
                        "access_token": "gho_private-access", "refresh_token": "ghr_private-refresh",
                        "expires_in": 28_800, "refresh_token_expires_in": 15_897_600,
                        "scope": "read:user,offline_access",
                    }, request=request)

                app.state.github_copilot_oauth = GitHubCopilotOAuth(
                    root / "kardo.sqlite3",
                    CredentialStore(root / "token.dpapi", TestProtector()),
                    client_factory=lambda **kwargs: httpx.Client(transport=httpx.MockTransport(handler), **kwargs),
                    clock=lambda: now[0],
                )
                async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1") as client:
                    self.assertEqual((await client.get("/api/copilot/oauth/status")).status_code, 401)
                    headers = {"Authorization": f"Bearer {token}"}
                    configured = await client.put("/api/copilot/oauth-client", headers=headers,
                        json={"client_id": "C" * 20})
                    self.assertEqual(configured.status_code, 200)
                    started = await client.post("/api/copilot/oauth/start", headers=headers, json={})
                    self.assertEqual(started.status_code, 200)
                    self.assertNotIn("D" * 40, started.text)
                    now[0] += 5
                    connected = await client.post("/api/copilot/oauth/poll", headers=headers, json={})
                    self.assertEqual(connected.json(), {"status": "connected"})
                    status = await client.get("/api/copilot/oauth/status", headers=headers)
                    self.assertTrue(status.json()["authorized"])
                    self.assertNotIn("gho_private-access", status.text)
                    self.assertNotIn("ghr_private-refresh", status.text)
                    removed = await client.delete("/api/copilot/oauth/connection", headers=headers)
                    self.assertEqual(removed.json(), {"configured": False, "authorized": False})
    def test_rejects_unexpected_verification_uri(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            database = root / "kardo.sqlite3"
            migrate(database)
            store = CredentialStore(root / "token.dpapi", TestProtector())
            payload = {
                "device_code": "D" * 40, "user_code": "ABCD-EFGH",
                "verification_uri": "https://attacker.invalid/device",
                "expires_in": 600, "interval": 5,
            }

            def handler(request: httpx.Request) -> httpx.Response:
                return httpx.Response(200, json=payload, request=request)

            connector = GitHubCopilotOAuth(
                database, store,
                client_factory=lambda **kwargs: httpx.Client(transport=httpx.MockTransport(handler), **kwargs),
            )
            connector.configure("B" * 20)
            with self.assertRaisesRegex(CopilotOAuthError, "response_invalid"):
                connector.begin()
            self.assertFalse(connector.status()["pending"])


if __name__ == "__main__":
    unittest.main()
