from __future__ import annotations

import ipaddress
import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

from .database import connect


class OmniRouteError(RuntimeError):
    def __init__(self, code: str, *, status_code: int | None = None) -> None:
        super().__init__(code)
        self.code = code
        self.status_code = status_code


@dataclass(frozen=True)
class ModelInfo:
    id: str
    provider: str | None
    context_length: int | None
    max_output_tokens: int | None
    capabilities: frozenset[str]
    reasoning_efforts: frozenset[str]


@dataclass(frozen=True)
class RoutingProfile:
    name: str
    preferred_model_ids: tuple[str, ...] = ()
    reasoning_effort: str | None = None


class OmniRouteClient:
    """Read-only local OmniRoute bridge; credentials are kept in memory only."""

    CAPABILITIES = {
        "attachment", "reasoning", "structured_output", "temperature",
        "thinking", "tool_calling", "vision",
    }

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:20128",
        *,
        api_key: str | None = None,
        management_token: str | None = None,
        timeout_seconds: float = 3.0,
    ) -> None:
        parsed = urlsplit(base_url)
        try:
            port = parsed.port
            host_is_loopback = parsed.hostname == "localhost" or (
                parsed.hostname is not None and ipaddress.ip_address(parsed.hostname).is_loopback
            )
        except ValueError as exc:
            raise OmniRouteError("invalid_omniroute_url") from exc
        if (
            parsed.scheme != "http"
            or not host_is_loopback
            or parsed.username is not None
            or parsed.password is not None
            or parsed.path not in {"", "/"}
            or parsed.query
            or parsed.fragment
            or (port is not None and not 1 <= port <= 65535)
        ):
            raise OmniRouteError("omniroute_must_use_loopback_http")
        if not 0.1 <= timeout_seconds <= 30:
            raise OmniRouteError("invalid_timeout")
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.management_token = management_token
        self.timeout_seconds = timeout_seconds

    def health(self) -> dict[str, object]:
        headers = self._auth_header(self.management_token)
        value = self._get_json("/api/monitoring/health", headers)
        system = value.get("system", {})
        version = system.get("version") if isinstance(system, dict) else None
        return {
            "status": str(value.get("status", "unknown")),
            "version": version if isinstance(version, str) else None,
            "checked_at": int(time.time()),
            "model_catalog_available": self.api_key is not None,
        }

    def models(self, capabilities: Iterable[str] = ()) -> list[ModelInfo]:
        required = tuple(sorted(set(capabilities)))
        if not set(required).issubset(self.CAPABILITIES):
            raise OmniRouteError("unsupported_model_capability")
        if not self.api_key:
            raise OmniRouteError("omniroute_api_key_required", status_code=401)
        query: list[tuple[str, str]] = [("prefix", "alias"), ("kind", "chat")]
        query.extend(("capability", capability) for capability in required)
        value = self._get_json("/v1/models?" + urlencode(query), self._auth_header(self.api_key))
        rows = value.get("data") if isinstance(value, dict) else None
        if not isinstance(rows, list):
            raise OmniRouteError("omniroute_catalog_invalid")
        result: list[ModelInfo] = []
        seen: set[str] = set()
        for row in rows:
            if not isinstance(row, dict):
                raise OmniRouteError("omniroute_catalog_invalid")
            model_id = row.get("id")
            if not isinstance(model_id, str) or not model_id or len(model_id) > 300:
                raise OmniRouteError("omniroute_catalog_invalid")
            if model_id in seen:
                raise OmniRouteError("omniroute_catalog_duplicate_id")
            seen.add(model_id)
            raw_capabilities = row.get("capabilities", [])
            if isinstance(raw_capabilities, dict):
                discovered = {key for key, supported in raw_capabilities.items() if supported is True}
            elif isinstance(raw_capabilities, list):
                discovered = {item for item in raw_capabilities if isinstance(item, str)}
            else:
                discovered = set()
            provider = row.get("owned_by")
            efforts = row.get("supported_reasoning_efforts", [])
            result.append(
                ModelInfo(
                    id=model_id,
                    provider=provider if isinstance(provider, str) else None,
                    context_length=self._positive_int(row.get("context_length")),
                    max_output_tokens=self._positive_int(row.get("max_output_tokens")),
                    capabilities=frozenset(discovered & self.CAPABILITIES),
                    reasoning_efforts=frozenset(
                        effort for effort in efforts if isinstance(effort, str)
                    ) if isinstance(efforts, list) else frozenset(),
                )
            )
        return result

    def _get_json(self, path: str, headers: dict[str, str]) -> dict[str, object]:
        request = Request(self.base_url + path, headers={**headers, "Accept": "application/json"})
        try:
            with urlopen(request, timeout=self.timeout_seconds) as response:
                if response.status < 200 or response.status >= 300:
                    raise OmniRouteError("omniroute_http_error", status_code=response.status)
                raw = response.read(5_000_001)
        except HTTPError as exc:
            if exc.code in {401, 403}:
                raise OmniRouteError("omniroute_auth_required", status_code=exc.code) from None
            raise OmniRouteError("omniroute_http_error", status_code=exc.code) from None
        except (URLError, TimeoutError, OSError):
            raise OmniRouteError("omniroute_unavailable") from None
        if len(raw) > 5_000_000:
            raise OmniRouteError("omniroute_response_too_large")
        try:
            value = json.loads(raw)
        except (json.JSONDecodeError, UnicodeDecodeError):
            raise OmniRouteError("omniroute_response_invalid_json") from None
        if not isinstance(value, dict):
            raise OmniRouteError("omniroute_response_invalid_shape")
        return value

    @staticmethod
    def _auth_header(token: str | None) -> dict[str, str]:
        if not token:
            return {}
        if any(not character.isprintable() or character.isspace() for character in token):
            raise OmniRouteError("invalid_omniroute_credential")
        return {"Authorization": f"Bearer {token}"}

    @staticmethod
    def _positive_int(value: object) -> int | None:
        return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else None


class ModelRouter:
    REQUIRED_CAPABILITIES = {
        "kardo-default": frozenset({"tool_calling"}),
        "kardo-planner": frozenset({"reasoning"}),
        "kardo-consultant": frozenset({"reasoning"}),
        "kardo-local": frozenset(),
    }

    def select(
        self,
        profile: RoutingProfile,
        catalog: Iterable[ModelInfo],
    ) -> ModelInfo:
        required = self.REQUIRED_CAPABILITIES.get(profile.name)
        if required is None:
            raise OmniRouteError("unknown_routing_profile")
        if len(set(profile.preferred_model_ids)) != len(profile.preferred_model_ids):
            raise OmniRouteError("routing_profile_duplicate_model")
        models = list(catalog)
        if profile.name == "kardo-local":
            models = [model for model in models if model.provider and model.provider.casefold() == "ollama"]
        models = [model for model in models if required.issubset(model.capabilities)]
        by_id = {model.id: model for model in models}
        if profile.preferred_model_ids:
            candidates = [by_id[model_id] for model_id in profile.preferred_model_ids if model_id in by_id]
        else:
            candidates = sorted(models, key=lambda model: model.id.casefold())
        if profile.reasoning_effort is not None:
            candidates = [model for model in candidates if profile.reasoning_effort in model.reasoning_efforts]
        if not candidates:
            raise OmniRouteError("no_discovered_model_matches_profile")
        return candidates[0]


@dataclass(frozen=True)
class RoutingProfileStore:
    database_path: Path

    def get(self, profile_name: str) -> RoutingProfile:
        if profile_name not in ModelRouter.REQUIRED_CAPABILITIES:
            raise OmniRouteError("unknown_routing_profile")
        with connect(self.database_path) as connection:
            row = connection.execute(
                "SELECT value FROM app_settings WHERE key = ?", (f"routing-profile:{profile_name}",)
            ).fetchone()
        if row is None:
            return RoutingProfile(profile_name)
        try:
            value = json.loads(row["value"])
            models = value.get("preferred_model_ids", [])
            effort = value.get("reasoning_effort")
        except (json.JSONDecodeError, AttributeError):
            raise OmniRouteError("routing_profile_invalid") from None
        if not isinstance(models, list) or not all(isinstance(model, str) for model in models):
            raise OmniRouteError("routing_profile_invalid")
        if effort is not None and not isinstance(effort, str):
            raise OmniRouteError("routing_profile_invalid")
        return RoutingProfile(profile_name, tuple(models), effort)

    def save(
        self,
        profile: RoutingProfile,
        *,
        catalog: Iterable[ModelInfo],
    ) -> None:
        if profile.name not in ModelRouter.REQUIRED_CAPABILITIES:
            raise OmniRouteError("unknown_routing_profile")
        if len(set(profile.preferred_model_ids)) != len(profile.preferred_model_ids):
            raise OmniRouteError("routing_profile_duplicate_model")
        discovered = {model.id: model for model in catalog}
        for model_id in profile.preferred_model_ids:
            model = discovered.get(model_id)
            if model is None:
                raise OmniRouteError("model_not_discovered")
            if not ModelRouter.REQUIRED_CAPABILITIES[profile.name].issubset(model.capabilities):
                raise OmniRouteError("model_capability_not_supported")
            if profile.name == "kardo-local" and (
                not model.provider or model.provider.casefold() != "ollama"
            ):
                raise OmniRouteError("model_not_local_ollama")
            if profile.reasoning_effort is not None and profile.reasoning_effort not in model.reasoning_efforts:
                raise OmniRouteError("reasoning_effort_not_supported")
        value = json.dumps(
            {
                "preferred_model_ids": profile.preferred_model_ids,
                "reasoning_effort": profile.reasoning_effort,
            },
            separators=(",", ":"),
        )
        with connect(self.database_path) as connection:
            connection.execute(
                """INSERT INTO app_settings(key, value, updated_at) VALUES (?, ?, ?)
                   ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at""",
                (f"routing-profile:{profile.name}", value, time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime())),
            )
            connection.commit()
