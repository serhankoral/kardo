from __future__ import annotations

import asyncio
import base64
import hashlib
import tempfile
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import httpx

from kardo_backend.app import create_app
from kardo_backend.config import Settings
from kardo_backend.credential_store import CredentialStore
from kardo_backend.database import migrate
from kardo_backend.gemini_notebook import GeminiNotebookConnector, NOTEBOOK_SCOPE, NotebookError


class TestProtector:
    def protect(self, plaintext: bytes) -> bytes:
        return bytes(value ^ 0xAA for value in plaintext)

    def unprotect(self, ciphertext: bytes) -> bytes:
        return bytes(value ^ 0xAA for value in ciphertext)


class GeminiNotebookTests(unittest.TestCase):
    def test_pkce_read_only_oauth_list_and_disconnect(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            database = root / "notebook.sqlite3"
            migrate(database)
            token_path = root / "gemini.dpapi"
            store = CredentialStore(token_path, TestProtector())

            def handler(request: httpx.Request) -> httpx.Response:
                if request.url == httpx.URL("https://oauth2.googleapis.com/token"):
                    data = parse_qs(request.content.decode("ascii"))
                    if data.get("grant_type") == ["authorization_code"]:
                        self.assertEqual(data.get("client_id"), ["123456789012-test.apps.googleusercontent.com"])
                        self.assertTrue(data.get("code_verifier", [""])[0])
                        self.assertNotIn("client_secret", data)
                        return httpx.Response(200, json={"refresh_token": "fake-refresh-token", "scope": NOTEBOOK_SCOPE}, request=request)
                    self.assertEqual(data.get("grant_type"), ["refresh_token"])
                    self.assertEqual(data.get("refresh_token"), ["fake-refresh-token"])
                    return httpx.Response(200, json={"access_token": "fake-access-token"}, request=request)
                self.assertEqual(str(request.url), "https://notebook.googleapis.com/v1/notebooks?pageSize=20")
                self.assertEqual(request.headers.get("Authorization"), "Bearer fake-access-token")
                return httpx.Response(200, json={"notebooks": [{"name": "notebooks/one", "displayName": "Research"}]}, request=request)

            connector = GeminiNotebookConnector(
                database, store,
                client_factory=lambda **kwargs: httpx.Client(transport=httpx.MockTransport(handler), **kwargs),
            )
            self.assertEqual(connector.status()["authorized"], False)
            with self.assertRaisesRegex(NotebookError, "oauth_client_id_missing"):
                connector.begin_auth(49173)
            connector.configure("123456789012-test.apps.googleusercontent.com")
            flow = connector.begin_auth(49173)
            parsed = urlparse(flow["authorization_url"])
            query = parse_qs(parsed.query)
            self.assertEqual(parsed.hostname, "accounts.google.com")
            self.assertEqual(query["scope"], [NOTEBOOK_SCOPE])
            self.assertEqual(query["code_challenge_method"], ["S256"])
            challenge = base64.urlsafe_b64encode(hashlib.sha256(connector._pending.verifier.encode()).digest()).decode().rstrip("=")
            self.assertEqual(query["code_challenge"], [challenge])
            state = query["state"][0]
            with self.assertRaisesRegex(NotebookError, "oauth_state_invalid"):
                connector.finish_auth(state="wrong-state", code="fixture-code")
            connector.finish_auth(state=state, code="fixture-code")
            self.assertTrue(store.configured())
            self.assertNotIn("fake-refresh-token", token_path.read_text(encoding="latin-1"))
            result = connector.list_notebooks(page_size=20)
            self.assertEqual(result["notebooks"][0]["displayName"], "Research")
            self.assertIsNone(result["next_page_token"])
            self.assertEqual(connector.disable(), {"configured": False, "authorized": False})
            self.assertFalse(store.configured())

    def test_expired_pending_flow_and_expired_refresh_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            database = root / "notebook.sqlite3"
            migrate(database)
            now = [1000.0]
            store = CredentialStore(root / "token.dpapi", TestProtector())
            connector = GeminiNotebookConnector(database, store, clock=lambda: now[0])
            connector.configure("123456789012-test.apps.googleusercontent.com")
            query = parse_qs(urlparse(connector.begin_auth(49173)["authorization_url"]).query)
            now[0] += 301
            with self.assertRaisesRegex(NotebookError, "oauth_request_expired"):
                connector.finish_auth(state=query["state"][0], code="expired")
            with self.assertRaisesRegex(NotebookError, "oauth_not_authorized"):
                connector.list_notebooks()

            store.save("expired-refresh-token")
            def expired(**kwargs):
                def handler(request: httpx.Request) -> httpx.Response:
                    return httpx.Response(400, json={"error": "invalid_grant", "error_description": "secret must not be exposed"}, request=request)
                return httpx.Client(transport=httpx.MockTransport(handler), **kwargs)
            connector.client_factory = expired
            with self.assertRaisesRegex(NotebookError, "oauth_refresh_failed") as raised:
                connector.list_notebooks()
            self.assertNotIn("secret", str(raised.exception))

    def test_authenticated_api_configuration_and_oauth_callback_use_fixtures(self) -> None:
        asyncio.run(self._exercise_api())

    async def _exercise_api(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            database = root / "api.sqlite3"
            token = "local-test-token"
            app = create_app(Settings(database_path=database, api_token=token))
            async with app.router.lifespan_context(app):
                store = CredentialStore(root / "credentials" / "gemini.dpapi", TestProtector())
                def handler(request: httpx.Request) -> httpx.Response:
                    if request.url.host == "oauth2.googleapis.com":
                        return httpx.Response(200, json={"refresh_token": "synthetic-refresh", "scope": NOTEBOOK_SCOPE}, request=request)
                    return httpx.Response(200, json={"access_token": "synthetic-access"}, request=request)
                connector = GeminiNotebookConnector(database, store,
                    client_factory=lambda **kwargs: httpx.Client(transport=httpx.MockTransport(handler), **kwargs))
                app.state.gemini_notebook = connector
                async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1:49173") as client:
                    self.assertEqual((await client.get("/api/notebook/status")).status_code, 401)
                    headers = {"Authorization": f"Bearer {token}"}
                    saved = await client.put("/api/notebook/oauth-client", headers=headers,
                        json={"client_id": "123456789012-test.apps.googleusercontent.com"})
                    self.assertEqual(saved.status_code, 200)
                    started = await client.post("/api/notebook/oauth/start", headers=headers, json={})
                    self.assertEqual(started.status_code, 200)
                    state = parse_qs(urlparse(started.json()["authorization_url"]).query)["state"][0]
                    callback = await client.get("/api/notebook/oauth/callback", params={"code": "fixture-code", "state": state})
                    self.assertEqual(callback.status_code, 200)
                    self.assertIn("connection completed", callback.text)
                    status = await client.get("/api/notebook/status", headers=headers)
                    self.assertTrue(status.json()["authorized"])
                    removed = await client.delete("/api/notebook/connection", headers=headers)
                    self.assertEqual(removed.json(), {"configured": False, "authorized": False})


if __name__ == "__main__":
    unittest.main()
