from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import re
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable
from urllib.parse import urlencode

import httpx

from .credential_store import CredentialError, CredentialStore
from .database import connect


class NotebookError(RuntimeError):
    def __init__(self, code: str, *, status_code: int = 422) -> None:
        super().__init__(code)
        self.code = code
        self.status_code = status_code


NOTEBOOK_SCOPE = "https://www.googleapis.com/auth/notebook.readonly"
AUTH_ENDPOINT = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"
API_ENDPOINT = "https://notebook.googleapis.com/v1"
_CLIENT_ID = re.compile(r"^[A-Za-z0-9._-]{10,256}\.apps\.googleusercontent\.com$")


@dataclass(frozen=True)
class PendingOAuth:
    state: str
    verifier: str
    redirect_uri: str
    expires_at: float


class GeminiNotebookConnector:
    """Optional, read-only Gemini Notebook API connector using user OAuth + PKCE."""

    def __init__(self, database_path: Path, token_store: CredentialStore, *,
                 client_factory: Callable[..., httpx.Client] = httpx.Client,
                 clock: Callable[[], float] = time.time) -> None:
        self.database_path = database_path
        self.token_store = token_store
        self.client_factory = client_factory
        self.clock = clock
        self._lock = threading.Lock()
        self._pending: PendingOAuth | None = None

    def _client_id(self) -> str | None:
        with connect(self.database_path) as connection:
            row = connection.execute("SELECT value FROM app_settings WHERE key='gemini_notebook_client_id'").fetchone()
        return str(row["value"]) if row else None

    def configure(self, client_id: str) -> dict[str, bool]:
        if not isinstance(client_id, str) or _CLIENT_ID.fullmatch(client_id.strip()) is None:
            raise NotebookError("oauth_client_id_invalid")
        normalized = client_id.strip()
        with connect(self.database_path) as connection:
            connection.execute(
                "INSERT INTO app_settings(key, value) VALUES ('gemini_notebook_client_id', ?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (normalized,)
            )
            connection.commit()
        return {"configured": True}

    def status(self) -> dict[str, object]:
        client_id = self._client_id()
        return {"configured": bool(client_id), "authorized": self.token_store.configured(),
                "scope": NOTEBOOK_SCOPE, "read_only": True}

    def begin_auth(self, port: int) -> dict[str, str]:
        client_id = self._client_id()
        if not client_id:
            raise NotebookError("oauth_client_id_missing")
        if not isinstance(port, int) or not 1 <= port <= 65535:
            raise NotebookError("oauth_redirect_port_invalid")
        state = secrets.token_urlsafe(32)
        verifier = secrets.token_urlsafe(64)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest()).decode("ascii").rstrip("=")
        redirect_uri = f"http://127.0.0.1:{port}/api/notebook/oauth/callback"
        query = urlencode({
            "client_id": client_id, "redirect_uri": redirect_uri, "response_type": "code",
            "scope": NOTEBOOK_SCOPE, "state": state, "code_challenge": challenge,
            "code_challenge_method": "S256", "access_type": "offline",
        })
        with self._lock:
            self._pending = PendingOAuth(state, verifier, redirect_uri, self.clock() + 300)
        return {"authorization_url": f"{AUTH_ENDPOINT}?{query}", "redirect_uri": redirect_uri}

    def finish_auth(self, *, state: str, code: str) -> None:
        if not isinstance(state, str) or not isinstance(code, str) or not code or len(code) > 4096:
            raise NotebookError("oauth_callback_invalid", status_code=400)
        with self._lock:
            pending = self._pending
            if pending is None or pending.expires_at <= self.clock():
                self._pending = None
                raise NotebookError("oauth_request_expired", status_code=400)
            if not hmac.compare_digest(state, pending.state):
                raise NotebookError("oauth_state_invalid", status_code=400)
            self._pending = None
        client_id = self._client_id()
        if not client_id:
            raise NotebookError("oauth_client_id_missing")
        try:
            with self.client_factory(timeout=10, follow_redirects=False) as client:
                response = client.post(TOKEN_ENDPOINT, data={
                    "client_id": client_id, "code": code, "code_verifier": pending.verifier,
                    "grant_type": "authorization_code", "redirect_uri": pending.redirect_uri,
                })
        except httpx.HTTPError:
            raise NotebookError("oauth_token_exchange_unavailable", status_code=503) from None
        if response.status_code != 200:
            raise NotebookError("oauth_token_exchange_rejected", status_code=401)
        try:
            payload = response.json()
            refresh_token = payload.get("refresh_token")
            scopes = str(payload.get("scope", "")).split()
        except (ValueError, AttributeError):
            raise NotebookError("oauth_token_response_invalid", status_code=502) from None
        if not isinstance(refresh_token, str) or not refresh_token:
            raise NotebookError("oauth_refresh_token_missing", status_code=502)
        if scopes and NOTEBOOK_SCOPE not in scopes:
            raise NotebookError("oauth_read_only_scope_missing", status_code=403)
        try:
            self.token_store.save(refresh_token)
        except CredentialError as exc:
            raise NotebookError(exc.code, status_code=500) from None

    def list_notebooks(self, *, page_size: int = 50, page_token: str | None = None) -> dict[str, object]:
        if not isinstance(page_size, int) or not 1 <= page_size <= 100:
            raise NotebookError("notebook_page_size_invalid")
        if page_token is not None and (not isinstance(page_token, str) or len(page_token) > 2048):
            raise NotebookError("notebook_page_token_invalid")
        client_id = self._client_id()
        if not client_id:
            raise NotebookError("oauth_client_id_missing", status_code=409)
        try:
            refresh_token = self.token_store.load()
        except CredentialError:
            raise NotebookError("oauth_not_authorized", status_code=401) from None
        try:
            with self.client_factory(timeout=10, follow_redirects=False) as client:
                token_response = client.post(TOKEN_ENDPOINT, data={
                    "client_id": client_id, "refresh_token": refresh_token,
                    "grant_type": "refresh_token",
                })
                if token_response.status_code != 200:
                    raise NotebookError("oauth_refresh_failed", status_code=401)
                access_token = token_response.json().get("access_token")
                if not isinstance(access_token, str) or not access_token:
                    raise NotebookError("oauth_refresh_response_invalid", status_code=502)
                params: dict[str, str | int] = {"pageSize": page_size}
                if page_token:
                    params["pageToken"] = page_token
                response = client.get(
                    f"{API_ENDPOINT}/notebooks", params=params,
                    headers={"Authorization": f"Bearer {access_token}"},
                )
        except NotebookError:
            raise
        except httpx.HTTPError:
            raise NotebookError("notebook_api_unavailable", status_code=503) from None
        if response.status_code == 401:
            raise NotebookError("notebook_authorization_expired", status_code=401)
        if response.status_code != 200:
            raise NotebookError("notebook_api_request_failed", status_code=502)
        try:
            payload = response.json()
            notebooks = payload.get("notebooks", [])
            next_token = payload.get("nextPageToken")
        except (ValueError, AttributeError):
            raise NotebookError("notebook_api_response_invalid", status_code=502) from None
        if not isinstance(notebooks, list) or len(notebooks) > 100:
            raise NotebookError("notebook_api_response_invalid", status_code=502)
        return {"notebooks": notebooks, "next_page_token": next_token if isinstance(next_token, str) else None}

    def disable(self) -> dict[str, bool]:
        with self._lock:
            self._pending = None
        try:
            self.token_store.delete()
        except CredentialError as exc:
            raise NotebookError(exc.code, status_code=500) from None
        with connect(self.database_path) as connection:
            connection.execute("DELETE FROM app_settings WHERE key='gemini_notebook_client_id'")
            connection.commit()
        return {"configured": False, "authorized": False}
