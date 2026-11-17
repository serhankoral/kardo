from __future__ import annotations

import ipaddress
import json
import socket
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


class LocalAgentError(RuntimeError):
    def __init__(self, code: str, *, status_code: int = 503) -> None:
        super().__init__(code)
        self.code = code
        self.status_code = status_code


@dataclass(frozen=True)
class LocalModel:
    name: str
    family: str | None
    size: int | None


class OllamaLocalClient:
    """Explicit loopback-only Ollama access; never routes to a cloud provider."""

    MAX_RESPONSE_BYTES = 2_000_000
    MAX_MODELS = 500
    MAX_PROMPT_CHARS = 100_000
    MAX_OUTPUT_CHARS = 20_000

    def __init__(self, base_url: str = "http://127.0.0.1:11434", *, timeout_seconds: float = 3.0) -> None:
        parsed = urlsplit(base_url)
        try:
            host = parsed.hostname
            port = parsed.port
        except ValueError as exc:
            raise LocalAgentError("local_endpoint_invalid", status_code=422) from exc
        try:
            loopback = host == "localhost" or (host is not None and ipaddress.ip_address(host).is_loopback)
        except ValueError:
            loopback = False
        if (parsed.scheme != "http" or not loopback or parsed.username is not None
                or parsed.password is not None or parsed.path not in {"", "/"}
                or parsed.query or parsed.fragment or (port is not None and not 1 <= port <= 65535)):
            raise LocalAgentError("local_endpoint_must_be_loopback_http", status_code=422)
        if not 0.1 <= timeout_seconds <= 30:
            raise LocalAgentError("local_timeout_invalid", status_code=422)
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds

    def status(self) -> dict[str, object]:
        version = self._get("/api/version").get("version")
        if not isinstance(version, str):
            raise LocalAgentError("local_version_invalid", status_code=502)
        models = self.models()
        qwen_models = [model.name for model in models if (model.family or "").casefold().startswith("qwen")
                       or model.name.casefold().startswith("qwen")]
        return {
            "status": "healthy", "version": version,
            "model_count": len(models), "models": [model.name for model in models],
            "qwen_models": qwen_models,
            "qwen_available": bool(qwen_models),
        }

    def models(self) -> list[LocalModel]:
        value = self._get("/api/tags")
        rows = value.get("models")
        if not isinstance(rows, list) or len(rows) > self.MAX_MODELS:
            raise LocalAgentError("local_model_catalog_invalid", status_code=502)
        result: list[LocalModel] = []
        seen: set[str] = set()
        for row in rows:
            if not isinstance(row, dict) or not isinstance(row.get("name"), str):
                raise LocalAgentError("local_model_catalog_invalid", status_code=502)
            name = row["name"]
            if not name or len(name) > 256 or name in seen:
                raise LocalAgentError("local_model_catalog_invalid", status_code=502)
            details = row.get("details", {})
            family = details.get("family") if isinstance(details, dict) else None
            size = row.get("size")
            result.append(LocalModel(name, family if isinstance(family, str) else None,
                                     size if isinstance(size, int) and size >= 0 else None))
            seen.add(name)
        return result

    def generate(self, model: str, prompt: str, *, max_output_tokens: int = 512) -> dict[str, object]:
        if not isinstance(model, str) or not model or len(model) > 256:
            raise LocalAgentError("local_model_invalid", status_code=422)
        if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > self.MAX_PROMPT_CHARS:
            raise LocalAgentError("local_prompt_invalid", status_code=422)
        if not isinstance(max_output_tokens, int) or not 1 <= max_output_tokens <= 4096:
            raise LocalAgentError("local_output_limit_invalid", status_code=422)
        if model not in {item.name for item in self.models()}:
            raise LocalAgentError("local_model_unavailable", status_code=422)
        request = Request(
            self.base_url + "/api/generate",
            data=json.dumps({
                "model": model, "prompt": prompt, "stream": False,
                "options": {"num_predict": max_output_tokens},
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"}, method="POST",
        )
        value = self._request_json(request)
        output = value.get("response")
        if not isinstance(output, str):
            raise LocalAgentError("local_generation_invalid", status_code=502)
        bounded = output[:self.MAX_OUTPUT_CHARS]
        return {
            "model": model, "response": bounded,
            "truncated": len(output) > len(bounded),
            "reported_output_tokens": value.get("eval_count") if isinstance(value.get("eval_count"), int) else None,
        }

    def _get(self, path: str) -> dict[str, object]:
        return self._request_json(Request(self.base_url + path, headers={"Accept": "application/json"}))

    def _request_json(self, request: Request) -> dict[str, object]:
        try:
            with urlopen(request, timeout=self.timeout_seconds) as response:
                payload = response.read(self.MAX_RESPONSE_BYTES + 1)
        except HTTPError as exc:
            raise LocalAgentError("local_service_http_error", status_code=502) from exc
        except (URLError, TimeoutError, socket.timeout, OSError) as exc:
            raise LocalAgentError("local_service_unavailable") from exc
        if len(payload) > self.MAX_RESPONSE_BYTES:
            raise LocalAgentError("local_response_too_large", status_code=502)
        try:
            value = json.loads(payload)
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise LocalAgentError("local_response_invalid", status_code=502) from exc
        if not isinstance(value, dict):
            raise LocalAgentError("local_response_invalid", status_code=502)
        return value
