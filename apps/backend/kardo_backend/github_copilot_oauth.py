from __future__ import annotations

import json
import re
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import httpx

from .credential_store import CredentialError, CredentialStore
from .database import connect


class CopilotOAuthError(RuntimeError):
    def __init__(self, code: str, *, status_code: int = 422) -> None:
        super().__init__(code)
        self.code = code
        self.status_code = status_code


CLIENT_ID_PATTERN = re.compile(r"^[A-Za-z0-9._-]{20,64}$")
DEVICE_CODE_ENDPOINT = "https://github.com/login/device/code"
TOKEN_ENDPOINT = "https://github.com/login/oauth/access_token"
VERIFICATION_URI = "https://github.com/login/device"
USER_ENDPOINT = "https://api.github.com/user"
OAUTH_SCOPE = "read:user offline_access"


@dataclass(frozen=True)
class PendingDeviceFlow:
    device_code: str
    interval: int
    expires_at: float
    next_poll_at: float


class GitHubCopilotOAuth:
    """Kardo-owned GitHub device authorization; never reads another app's token store."""

    def __init__(
        self,
        database_path: Path,
        token_store: CredentialStore,
        *,
        client_factory: Callable[..., httpx.Client] = httpx.Client,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.database_path = database_path
        self.token_store = token_store
        self.client_factory = client_factory
        self.clock = clock
        self._lock = threading.Lock()
        self._pending: PendingDeviceFlow | None = None

    def _client_id(self) -> str | None:
        with connect(self.database_path) as connection:
            row = connection.execute(
                "SELECT value FROM app_settings WHERE key='github_copilot_oauth_client_id'"
            ).fetchone()
        return str(row["value"]) if row else None

    def configure(self, client_id: str) -> dict[str, bool]:
        if not isinstance(client_id, str) or CLIENT_ID_PATTERN.fullmatch(client_id.strip()) is None:
            raise CopilotOAuthError("github_copilot_client_id_invalid")
        normalized = client_id.strip()
        current = self._client_id()
        if current is not None and current != normalized:
            try:
                self.token_store.delete()
            except CredentialError as error:
                raise CopilotOAuthError(error.code, status_code=500) from None
        with connect(self.database_path) as connection:
            connection.execute(
                "INSERT INTO app_settings(key, value) VALUES ('github_copilot_oauth_client_id', ?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (normalized,)
            )
            connection.commit()
        with self._lock:
            self._pending = None
        return {"configured": True}

    def status(self) -> dict[str, object]:
        client_id = self._client_id()
        expires_at: int | None = None
        account_login: str | None = None
        authorized = False
        if client_id and self.token_store.configured():
            try:
                token = self._load_token()
                authorized = int(token["refresh_token_expires_at"]) > int(self.clock())
                expires_at = int(token["access_token_expires_at"])
                account_login = str(token["account_login"]) if authorized else None
            except CopilotOAuthError:
                authorized = False
        with self._lock:
            pending = self._pending
            if pending and pending.expires_at <= self.clock():
                self._pending = None
                pending = None
        return {
            "configured": bool(client_id), "authorized": authorized,
            "pending": pending is not None,
            "access_token_expires_at": expires_at,
            "account_login": account_login,
        }

    def begin(self) -> dict[str, object]:
        client_id = self._client_id()
        if not client_id:
            raise CopilotOAuthError("github_copilot_client_id_missing", status_code=409)
        try:
            with self.client_factory(timeout=10, follow_redirects=False) as client:
                response = client.post(
                    DEVICE_CODE_ENDPOINT,
                    data={"client_id": client_id, "scope": OAUTH_SCOPE},
                    headers={"Accept": "application/json"},
                )
        except httpx.HTTPError:
            raise CopilotOAuthError("github_copilot_oauth_unavailable", status_code=503) from None
        if response.status_code != 200:
            raise CopilotOAuthError("github_copilot_oauth_start_rejected", status_code=502)
        try:
            payload = response.json()
            device_code = payload.get("device_code")
            user_code = payload.get("user_code")
            verification_uri = payload.get("verification_uri")
            expires_in = payload.get("expires_in")
            interval = payload.get("interval", 5)
        except (ValueError, AttributeError):
            raise CopilotOAuthError("github_copilot_oauth_response_invalid", status_code=502) from None
        if (
            not isinstance(device_code, str) or re.fullmatch(r"[A-Za-z0-9]{40}", device_code) is None
            or not isinstance(user_code, str) or re.fullmatch(r"[A-Z0-9]{4}-[A-Z0-9]{4}", user_code) is None
            or verification_uri != VERIFICATION_URI
            or not isinstance(expires_in, int) or not 60 <= expires_in <= 900
            or not isinstance(interval, int) or not 1 <= interval <= 60
        ):
            raise CopilotOAuthError("github_copilot_oauth_response_invalid", status_code=502)
        with self._lock:
            self._pending = PendingDeviceFlow(
                device_code, interval, self.clock() + expires_in, self.clock() + interval,
            )
        return {
            "user_code": user_code,
            "verification_uri": VERIFICATION_URI,
            "interval": interval,
            "expires_in": expires_in,
        }

    def poll(self) -> dict[str, object]:
        client_id = self._client_id()
        if not client_id:
            raise CopilotOAuthError("github_copilot_client_id_missing", status_code=409)
        with self._lock:
            pending = self._pending
            if pending is None:
                raise CopilotOAuthError("github_copilot_oauth_not_pending", status_code=409)
            if pending.expires_at <= self.clock():
                self._pending = None
                raise CopilotOAuthError("github_copilot_oauth_expired", status_code=410)
            if pending.next_poll_at > self.clock():
                return {
                    "status": "pending",
                    "interval": max(1, int(pending.next_poll_at - self.clock() + 0.999)),
                }
        try:
            with self.client_factory(timeout=10, follow_redirects=False) as client:
                response = client.post(
                    TOKEN_ENDPOINT,
                    data={
                        "client_id": client_id,
                        "device_code": pending.device_code,
                        "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
                    },
                    headers={"Accept": "application/json"},
                )
        except httpx.HTTPError:
            raise CopilotOAuthError("github_copilot_oauth_unavailable", status_code=503) from None
        if response.status_code != 200:
            raise CopilotOAuthError("github_copilot_oauth_poll_rejected", status_code=502)
        try:
            payload = response.json()
        except ValueError:
            raise CopilotOAuthError("github_copilot_oauth_response_invalid", status_code=502) from None
        if not isinstance(payload, dict):
            raise CopilotOAuthError("github_copilot_oauth_response_invalid", status_code=502)
        error = payload.get("error")
        if error == "authorization_pending":
            with self._lock:
                self._pending = PendingDeviceFlow(
                    pending.device_code, pending.interval, pending.expires_at,
                    self.clock() + pending.interval,
                )
            return {"status": "pending", "interval": pending.interval}
        if error == "slow_down":
            with self._lock:
                self._pending = PendingDeviceFlow(
                    pending.device_code, pending.interval + 5, pending.expires_at,
                    self.clock() + pending.interval + 5,
                )
                pending = self._pending
            return {"status": "pending", "interval": pending.interval}
        if error == "access_denied":
            with self._lock:
                self._pending = None
            raise CopilotOAuthError("github_copilot_oauth_denied", status_code=403)
        if error == "expired_token":
            with self._lock:
                self._pending = None
            raise CopilotOAuthError("github_copilot_oauth_expired", status_code=410)
        if error is not None:
            raise CopilotOAuthError("github_copilot_oauth_exchange_rejected", status_code=401)
        access_token = payload.get("access_token")
        refresh_token = payload.get("refresh_token")
        expires_in = payload.get("expires_in")
        refresh_expires_in = payload.get("refresh_token_expires_in")
        scope = payload.get("scope", "")
        if (
            not isinstance(access_token, str) or not access_token.startswith(("gho_", "ghu_"))
            or not isinstance(refresh_token, str) or not refresh_token.startswith("ghr_")
            or not isinstance(expires_in, int) or not 60 <= expires_in <= 86_400
            or not isinstance(refresh_expires_in, int) or not 60 <= refresh_expires_in <= 31_536_000
            or not isinstance(scope, str) or "read:user" not in scope.replace(",", " ").split()
        ):
            raise CopilotOAuthError("github_copilot_token_response_invalid", status_code=502)
        identity = self._fetch_identity(access_token)
        self._save_token({
            "access_token": access_token,
            "refresh_token": refresh_token,
            "access_token_expires_at": int(self.clock()) + expires_in,
            "refresh_token_expires_at": int(self.clock()) + refresh_expires_in,
            "account_id": identity["id"],
            "account_login": identity["login"],
        })
        with self._lock:
            self._pending = None
        return {"status": "connected"}

    def _load_token(self) -> dict[str, object]:
        try:
            payload = json.loads(self.token_store.load())
        except (CredentialError, ValueError):
            raise CopilotOAuthError("github_copilot_token_unavailable", status_code=401) from None
        if (
            not isinstance(payload, dict)
            or not isinstance(payload.get("access_token"), str)
            or not isinstance(payload.get("refresh_token"), str)
            or not isinstance(payload.get("access_token_expires_at"), int)
            or not isinstance(payload.get("refresh_token_expires_at"), int)
            or not isinstance(payload.get("account_id"), int)
            or not isinstance(payload.get("account_login"), str)
        ):
            raise CopilotOAuthError("github_copilot_token_unavailable", status_code=401)
        return payload

    def _save_token(self, token: dict[str, object]) -> None:
        try:
            self.token_store.save(json.dumps(token, separators=(",", ":")))
        except CredentialError as error:
            raise CopilotOAuthError(error.code, status_code=500) from None

    def sdk_access_token(self) -> str:
        token = self._load_token()
        now = int(self.clock())
        if int(token["access_token_expires_at"]) > now + 300:
            return str(token["access_token"])
        if int(token["refresh_token_expires_at"]) <= now:
            raise CopilotOAuthError("github_copilot_reauthorization_required", status_code=401)
        client_id = self._client_id()
        if not client_id:
            raise CopilotOAuthError("github_copilot_client_id_missing", status_code=409)
        try:
            with self.client_factory(timeout=10, follow_redirects=False) as client:
                response = client.post(
                    TOKEN_ENDPOINT,
                    data={
                        "client_id": client_id,
                        "grant_type": "refresh_token",
                        "refresh_token": token["refresh_token"],
                    },
                    headers={"Accept": "application/json"},
                )
        except httpx.HTTPError:
            raise CopilotOAuthError("github_copilot_token_refresh_unavailable", status_code=503) from None
        if response.status_code != 200:
            raise CopilotOAuthError("github_copilot_reauthorization_required", status_code=401)
        try:
            payload = response.json()
        except ValueError:
            raise CopilotOAuthError("github_copilot_token_refresh_invalid", status_code=502) from None
        access_token = payload.get("access_token") if isinstance(payload, dict) else None
        refresh_token = payload.get("refresh_token") if isinstance(payload, dict) else None
        expires_in = payload.get("expires_in") if isinstance(payload, dict) else None
        refresh_expires_in = payload.get("refresh_token_expires_in") if isinstance(payload, dict) else None
        scope = payload.get("scope", "") if isinstance(payload, dict) else None
        if (
            not isinstance(access_token, str) or not access_token.startswith(("gho_", "ghu_"))
            or not isinstance(refresh_token, str) or not refresh_token.startswith("ghr_")
            or not isinstance(expires_in, int) or not 60 <= expires_in <= 86_400
            or not isinstance(refresh_expires_in, int) or not 60 <= refresh_expires_in <= 31_536_000
            or not isinstance(scope, str) or "read:user" not in scope.replace(",", " ").split()
        ):
            raise CopilotOAuthError("github_copilot_token_refresh_invalid", status_code=502)
        identity = self._fetch_identity(access_token)
        if identity["id"] != token["account_id"]:
            raise CopilotOAuthError("github_copilot_account_changed", status_code=403)
        token.update({
            "access_token": access_token,
            "refresh_token": refresh_token,
            "access_token_expires_at": now + expires_in,
            "refresh_token_expires_at": now + refresh_expires_in,
            "account_login": identity["login"],
        })
        self._save_token(token)
        return access_token

    def _fetch_identity(self, access_token: str) -> dict[str, object]:
        try:
            with self.client_factory(timeout=10, follow_redirects=False) as client:
                response = client.get(
                    USER_ENDPOINT,
                    headers={
                        "Authorization": f"Bearer {access_token}",
                        "Accept": "application/vnd.github+json",
                        "X-GitHub-Api-Version": "2022-11-28",
                        "User-Agent": "Kardo",
                    },
                )
        except httpx.HTTPError:
            raise CopilotOAuthError("github_copilot_identity_unavailable", status_code=503) from None
        if response.status_code != 200:
            raise CopilotOAuthError("github_copilot_identity_rejected", status_code=401)
        try:
            payload = response.json()
        except ValueError:
            raise CopilotOAuthError("github_copilot_identity_invalid", status_code=502) from None
        user_id = payload.get("id") if isinstance(payload, dict) else None
        login = payload.get("login") if isinstance(payload, dict) else None
        if (
            not isinstance(user_id, int) or isinstance(user_id, bool) or user_id <= 0
            or not isinstance(login, str) or not re.fullmatch(r"[A-Za-z0-9-]{1,39}", login)
        ):
            raise CopilotOAuthError("github_copilot_identity_invalid", status_code=502)
        return {"id": user_id, "login": login}

    def disconnect(self) -> dict[str, bool]:
        with self._lock:
            self._pending = None
        try:
            self.token_store.delete()
        except CredentialError as error:
            raise CopilotOAuthError(error.code, status_code=500) from None
        with connect(self.database_path) as connection:
            connection.execute("DELETE FROM app_settings WHERE key='github_copilot_oauth_client_id'")
            connection.commit()
        return {"configured": False, "authorized": False}
