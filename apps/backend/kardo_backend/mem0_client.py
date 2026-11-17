from __future__ import annotations

import json
import socket
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class Mem0Error(RuntimeError):
    def __init__(self, code: str, *, status_code: int = 503) -> None:
        super().__init__(code)
        self.code = code
        self.status_code = status_code


class Mem0Client:
    """Optional, read-only Mem0 Platform search; caller must obtain remote-query consent."""

    URL = "https://api.mem0.ai/v3/memories/search/"
    MAX_RESPONSE_BYTES = 1_000_000
    MAX_RESULTS = 8
    MAX_RESULT_CHARS = 6000

    def __init__(self, api_key: str, *, timeout_seconds: float = 8.0) -> None:
        if (not isinstance(api_key, str) or not api_key or len(api_key) > 16_384
                or any(not char.isprintable() or char.isspace() for char in api_key)):
            raise Mem0Error("mem0_credential_invalid", status_code=422)
        if not 0.1 <= timeout_seconds <= 30:
            raise Mem0Error("mem0_timeout_invalid", status_code=422)
        self.api_key = api_key
        self.timeout_seconds = timeout_seconds

    def search(self, query: str, *, user_id: str, consent: bool) -> list[dict[str, object]]:
        if consent is not True:
            raise Mem0Error("mem0_remote_consent_required", status_code=422)
        if not isinstance(query, str) or not query.strip() or len(query) > 2000:
            raise Mem0Error("mem0_query_invalid", status_code=422)
        if not isinstance(user_id, str) or not 1 <= len(user_id) <= 256:
            raise Mem0Error("mem0_scope_invalid", status_code=422)
        payload = json.dumps({"query": query, "filters": {"user_id": user_id}}).encode("utf-8")
        request = Request(
            self.URL, data=payload,
            headers={"Authorization": f"Token {self.api_key}", "Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urlopen(request, timeout=self.timeout_seconds) as response:
                raw = response.read(self.MAX_RESPONSE_BYTES + 1)
        except HTTPError as exc:
            raise Mem0Error("mem0_service_http_error", status_code=502) from exc
        except (URLError, TimeoutError, socket.timeout, OSError) as exc:
            raise Mem0Error("mem0_unavailable") from exc
        if len(raw) > self.MAX_RESPONSE_BYTES:
            raise Mem0Error("mem0_response_too_large", status_code=502)
        try:
            value = json.loads(raw)
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise Mem0Error("mem0_response_invalid", status_code=502) from exc
        rows = value.get("results") if isinstance(value, dict) else None
        if not isinstance(rows, list):
            raise Mem0Error("mem0_response_invalid", status_code=502)
        results: list[dict[str, object]] = []
        chars = 0
        for row in rows:
            if not isinstance(row, dict) or not isinstance(row.get("memory"), str):
                continue
            content = row["memory"]
            if len(results) >= self.MAX_RESULTS or chars >= self.MAX_RESULT_CHARS:
                break
            content = content[:self.MAX_RESULT_CHARS - chars]
            chars += len(content)
            results.append({
                "memory": content,
                "score": row.get("score") if isinstance(row.get("score"), (int, float)) else None,
                "source": "mem0",
            })
        return results
