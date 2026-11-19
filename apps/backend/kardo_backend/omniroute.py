from __future__ import annotations

import ipaddress
import json
import time
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Iterable
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import ProxyHandler, Request, build_opener

from .database import connect
from .pricing import estimate_token_cost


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


@dataclass(frozen=True)
class OmniRouteCompletion:
    content: str
    model: str
    provider: str
    input_tokens: int | None
    output_tokens: int | None
    total_tokens: int | None
    cost_usd: str | None
    cost_status: str
    estimated_cost_usd: str | None
    price_schedule_version: str | None
    estimated_cost_basis: str | None
    request_id: str | None
    decision: str | None


def _is_local_ollama_provider(provider: str | None) -> bool:
    return provider is not None and provider.casefold() in {"ollama", "ollama-local"}


def mask_provider_api_key(value: str) -> str:
    """Match OmniRoute's stable list-response mask without retaining the key."""
    return value[:8] + "****" + value[-4:]


def _is_masked_provider_api_key(value: object) -> bool:
    if not isinstance(value, str) or value.count("****") != 1:
        return False
    prefix, suffix = value.split("****")
    return (
        len(prefix) <= 8 and len(suffix) <= 4
        and "*" not in prefix and "*" not in suffix
        and bool(prefix or suffix)
    )


class OmniRouteClient:
    """Local OmniRoute bridge; credentials are kept in memory only."""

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
        # The endpoint is restricted to loopback; never send its credentials through a proxy.
        self._opener = build_opener(ProxyHandler({}))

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

    def chat_completion(
        self, model_id: str, messages: list[dict[str, str]], *, max_tokens: int = 2048,
        idempotency_key: str | None = None, timeout_seconds: float = 180,
        response_format: dict[str, str] | None = None,
    ) -> OmniRouteCompletion:
        """Create one non-streaming completion and retain only verifiable route telemetry."""
        if not self.api_key:
            raise OmniRouteError("omniroute_api_key_required", status_code=401)
        if (not isinstance(model_id, str) or not model_id or len(model_id) > 300
                or not isinstance(messages, list) or not messages or len(messages) > 100
                or any(not isinstance(item, dict) or set(item) != {"role", "content"}
                       or item["role"] not in {"system", "user", "assistant"}
                       or not isinstance(item["content"], str) or len(item["content"]) > 100_000
                       for item in messages)
                or not isinstance(max_tokens, int) or isinstance(max_tokens, bool)
                or not 1 <= max_tokens <= 16_384
                or not isinstance(timeout_seconds, (int, float)) or isinstance(timeout_seconds, bool)
                or not 1 <= timeout_seconds <= 600
                or response_format not in (None, {"type": "json_object"})):
            raise OmniRouteError("omniroute_completion_request_invalid")
        if idempotency_key is not None and (
            not isinstance(idempotency_key, str) or not idempotency_key
            or len(idempotency_key) > 200 or any(not char.isprintable() for char in idempotency_key)
        ):
            raise OmniRouteError("omniroute_idempotency_key_invalid")
        request_payload: dict[str, object] = {
            "model": model_id, "messages": messages, "max_tokens": max_tokens,
            "stream": False,
        }
        if response_format is not None:
            request_payload["response_format"] = response_format
        payload = json.dumps(request_payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        headers = {
            **self._auth_header(self.api_key),
            "Accept": "application/json", "Content-Type": "application/json",
        }
        if idempotency_key is not None:
            headers["Idempotency-Key"] = idempotency_key
        request = Request(self.base_url + "/v1/chat/completions", data=payload,
                          headers=headers, method="POST")
        try:
            with self._opener.open(request, timeout=timeout_seconds) as response:
                if response.status < 200 or response.status >= 300:
                    raise OmniRouteError("omniroute_http_error", status_code=response.status)
                raw = response.read(5_000_001)
                response_headers = response.headers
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
        try:
            choice = value["choices"][0]
            message = choice["message"]
            content = message["content"]
        except (TypeError, KeyError, IndexError):
            raise OmniRouteError("omniroute_completion_response_invalid") from None
        if not isinstance(content, str):
            raise OmniRouteError("omniroute_completion_response_invalid")
        usage = value.get("usage") if isinstance(value, dict) else None
        usage = usage if isinstance(usage, dict) else {}
        model = response_headers.get("X-OmniRoute-Model")
        provider = response_headers.get("X-OmniRoute-Provider")
        decision = response_headers.get("X-OmniRoute-Decision")
        if not provider and isinstance(decision, str):
            provider = next((part.split("=", 1)[1].strip() for part in decision.split(";")
                             if part.strip().startswith("provider=")), None)
        cost = self._nonnegative_decimal(response_headers.get("X-OmniRoute-Response-Cost"))
        input_tokens = self._token_count(usage.get("prompt_tokens"))
        output_tokens = self._token_count(usage.get("completion_tokens"))
        actual_model = model if isinstance(model, str) and model else "UNKNOWN"
        actual_provider = provider if isinstance(provider, str) and provider else "UNKNOWN"
        input_tokens = input_tokens if input_tokens is not None else self._token_count(
            response_headers.get("X-OmniRoute-Tokens-In")
        )
        output_tokens = output_tokens if output_tokens is not None else self._token_count(
            response_headers.get("X-OmniRoute-Tokens-Out")
        )
        estimated_cost, schedule_version, estimate_basis = estimate_token_cost(
            actual_provider, actual_model, input_tokens, output_tokens,
        )
        return OmniRouteCompletion(
            content=content,
            model=actual_model,
            provider=actual_provider,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=self._token_count(usage.get("total_tokens")),
            cost_usd=cost,
            cost_status="reported" if cost is not None and Decimal(cost) > 0 else
            "free_or_unpriced" if cost is not None else "UNKNOWN",
            estimated_cost_usd=estimated_cost,
            price_schedule_version=schedule_version,
            estimated_cost_basis=estimate_basis,
            request_id=response_headers.get("X-OmniRoute-Request-Id"),
            decision=decision,
        )

    def management_request(
        self, method: str, path: str, payload: dict[str, object] | None = None,
    ) -> dict[str, object]:
        """Call one narrowly selected OmniRoute management API; redact all remote error bodies."""
        if not self.management_token:
            raise OmniRouteError("omniroute_management_token_required", status_code=401)
        if method not in {"GET", "POST", "PATCH", "DELETE"}:
            raise OmniRouteError("omniroute_management_method_invalid")
        parsed_path = urlsplit(path)
        if (
            parsed_path.scheme or parsed_path.netloc or parsed_path.query or parsed_path.fragment
            or (parsed_path.path != "/api/providers" and not parsed_path.path.startswith("/api/providers/"))
            or ".." in parsed_path.path or "\\" in parsed_path.path
        ):
            raise OmniRouteError("omniroute_management_path_invalid")
        headers = {**self._auth_header(self.management_token), "Accept": "application/json"}
        body = None
        if payload is not None:
            body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            headers["Content-Type"] = "application/json"
        request = Request(self.base_url + path, data=body, headers=headers, method=method)
        try:
            with self._opener.open(request, timeout=self.timeout_seconds) as response:
                if response.status < 200 or response.status >= 300:
                    raise OmniRouteError("omniroute_management_http_error", status_code=response.status)
                raw = response.read(5_000_001)
        except HTTPError as exc:
            if exc.code in {401, 403}:
                raise OmniRouteError("omniroute_management_auth_required", status_code=exc.code) from None
            raise OmniRouteError("omniroute_management_http_error", status_code=exc.code) from None
        except (URLError, TimeoutError, OSError):
            raise OmniRouteError("omniroute_unavailable") from None
        if len(raw) > 5_000_000:
            raise OmniRouteError("omniroute_management_response_too_large")
        try:
            value = json.loads(raw)
        except (json.JSONDecodeError, UnicodeDecodeError):
            raise OmniRouteError("omniroute_management_response_invalid_json") from None
        if not isinstance(value, dict):
            raise OmniRouteError("omniroute_management_response_invalid_shape")
        return value

    def list_provider_connections(self) -> list[dict[str, object]]:
        value = self.management_request("GET", "/api/providers")
        rows = value.get("connections")
        if not isinstance(rows, list):
            raise OmniRouteError("omniroute_provider_list_invalid")
        return [self._public_provider_row(row, include_masked_api_key=True) for row in rows]

    def create_provider_connection(self, payload: dict[str, object]) -> dict[str, object]:
        value = self.management_request("POST", "/api/providers", payload)
        row = value.get("connection", value.get("providerConnection", value))
        if not isinstance(row, dict):
            raise OmniRouteError("omniroute_provider_create_invalid")
        safe = self._public_provider_row(row)
        if not isinstance(safe.get("id"), str) or not safe["id"]:
            raise OmniRouteError("omniroute_provider_create_invalid")
        return safe

    def update_provider_connection(
        self, connection_id: str, payload: dict[str, object],
    ) -> dict[str, object]:
        value = self.management_request(
            "PATCH", f"/api/providers/{quote(self._provider_id(connection_id), safe='')}", payload,
        )
        row = value.get("connection", value.get("providerConnection", value))
        if not isinstance(row, dict):
            raise OmniRouteError("omniroute_provider_update_invalid")
        return self._public_provider_row(row)

    def delete_provider_connection(self, connection_id: str) -> None:
        self.management_request(
            "DELETE", f"/api/providers/{quote(self._provider_id(connection_id), safe='')}",
        )

    def test_provider_connection(self, connection_id: str) -> dict[str, object]:
        value = self.management_request(
            "POST", f"/api/providers/{quote(self._provider_id(connection_id), safe='')}/test",
            {},
        )
        # Restrict this response to status/error text. Never surface unknown values that
        # could contain credentials or provider response bodies.
        result: dict[str, object] = {}
        success = value.get("success")
        if not isinstance(success, bool):
            success = value.get("valid")
        if isinstance(success, bool):
            result["success"] = success
        for key in ("status", "latencyMs", "modelCount"):
            item = value.get(key)
            if isinstance(item, bool):
                result[key] = item
            elif isinstance(item, str):
                result[key] = item[:500]
            elif isinstance(item, (int, float)) and not isinstance(item, bool) and item >= 0:
                result[key] = item
        return result

    def provider_models(self, connection_id: str) -> dict[str, object]:
        value = self.management_request(
            "GET", f"/api/providers/{quote(self._provider_id(connection_id), safe='')}/models",
        )
        # Model endpoints can return provider payloads. Return only model identifiers.
        rows = value.get("models", value.get("data", []))
        if not isinstance(rows, list):
            raise OmniRouteError("omniroute_provider_models_invalid")
        models: list[str] = []
        for row in rows:
            identifier = row if isinstance(row, str) else row.get("id") if isinstance(row, dict) else None
            if isinstance(identifier, str) and identifier and len(identifier) <= 300:
                models.append(identifier)
        return {"models": models}

    @staticmethod
    def _provider_id(value: str) -> str:
        if not isinstance(value, str) or not value or len(value) > 200 or not value.isprintable():
            raise OmniRouteError("omniroute_provider_id_invalid")
        return value

    @staticmethod
    def _public_provider_row(
        value: object, *, include_masked_api_key: bool = False,
    ) -> dict[str, object]:
        if not isinstance(value, dict):
            raise OmniRouteError("omniroute_provider_list_invalid")
        allowed = {"id", "provider", "authType", "name", "url", "isActive", "priority", "testStatus", "createdAt", "maxConcurrent"}
        result = {
            key: item for key, item in value.items()
            if key in allowed and isinstance(item, (str, bool, int, type(None)))
        }
        if "apiKey" in value:
            api_key = value["apiKey"]
            if api_key is None:
                if include_masked_api_key:
                    result["apiKey"] = None
            elif _is_masked_provider_api_key(api_key):
                if include_masked_api_key:
                    result["apiKey"] = api_key
            else:
                # A raw/unrecognized credential must never escape the adapter or
                # make a duplicate-prevention check silently fail open.
                raise OmniRouteError("omniroute_provider_key_mask_invalid")
        return result

    @staticmethod
    def _token_count(value: object) -> int | None:
        if isinstance(value, str) and value.isdecimal():
            value = int(value)
        return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None

    @staticmethod
    def _nonnegative_decimal(value: str | None) -> str | None:
        if value is None:
            return None
        try:
            number = Decimal(value)
        except InvalidOperation:
            return None
        if not number.is_finite() or number < 0:
            return None
        return format(number, "f")

    def _get_json(self, path: str, headers: dict[str, str]) -> dict[str, object]:
        request = Request(self.base_url + path, headers={**headers, "Accept": "application/json"})
        try:
            with self._opener.open(request, timeout=self.timeout_seconds) as response:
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
            models = [model for model in models if _is_local_ollama_provider(model.provider)]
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
                not _is_local_ollama_provider(model.provider)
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
