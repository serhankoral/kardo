from __future__ import annotations

import json
import hashlib
import re
import time
import uuid
import uuid
from pathlib import Path

from .database import connect
from .security import redact_secrets


class MemoryError(RuntimeError):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class MemoryService:
    SCOPES = {"global", "project", "agent", "preferences"}
    MAX_CONTENT_CHARS = 4000

    def __init__(self, database_path: Path, *, clock=time.time) -> None:
        self.database_path = database_path
        self.clock = clock

    @staticmethod
    def mem0_scope_id(scope_type: str, scope_id: str) -> str:
        digest = hashlib.sha256(scope_id.encode("utf-8")).hexdigest()
        return f"kardo:{scope_type}:{digest}"

    def save(self, *, scope_type: str, scope_id: str, content: str,
             provenance: str, consent: bool) -> dict[str, object]:
        if scope_type not in self.SCOPES:
            raise MemoryError("memory_scope_invalid")
        if (not isinstance(scope_id, str) or not 1 <= len(scope_id) <= 512
                or any(ord(char) < 32 for char in scope_id)):
            raise MemoryError("memory_scope_id_invalid")
        if ((scope_type == "global" and scope_id != "global")
                or (scope_type == "preferences" and scope_id != "default")):
            raise MemoryError("memory_scope_id_invalid")
        if not isinstance(content, str) or not content.strip() or len(content) > self.MAX_CONTENT_CHARS:
            raise MemoryError("memory_content_invalid")
        if (not isinstance(provenance, str) or not 1 <= len(provenance) <= 64
                or re.fullmatch(r"[a-zA-Z0-9_-]+", provenance) is None):
            raise MemoryError("memory_provenance_invalid")
        if consent is not True:
            raise MemoryError("memory_consent_required")
        safe_content = redact_secrets(content.strip())
        now = int(self.clock())
        item = {
            "memory_id": str(uuid.uuid4()), "scope_type": scope_type,
            "scope_id": scope_id, "content": safe_content,
            "provenance": provenance, "created_at": now,
        }
        with connect(self.database_path) as connection:
            connection.execute(
                """INSERT INTO memory_items
                   (memory_id, scope_type, scope_id, content, provenance, consented_at, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (item["memory_id"], scope_type, scope_id, safe_content, provenance, now, now),
            )
            connection.commit()
        return item

    def search(self, query: str, *, scope_type: str, scope_id: str,
               complexity: str = "simple", limit: int | None = None) -> list[dict[str, object]]:
        if not isinstance(query, str) or not query.strip() or len(query) > 2000:
            raise MemoryError("memory_query_invalid")
        if scope_type not in self.SCOPES or not isinstance(scope_id, str) or not scope_id:
            raise MemoryError("memory_scope_invalid")
        if complexity not in {"simple", "complex"}:
            raise MemoryError("memory_complexity_invalid")
        max_items, max_chars = (3, 1200) if complexity == "simple" else (8, 6000)
        if limit is not None:
            if not isinstance(limit, int) or not 1 <= limit <= max_items:
                raise MemoryError("memory_limit_invalid")
            max_items = limit
        scopes = [("global", "global"), ("preferences", "default"), (scope_type, scope_id)]
        if scope_type == "agent":
            # Agent memory is the requested scope; project records are never inferred.
            pass
        with connect(self.database_path) as connection:
            rows = connection.execute(
                """SELECT memory_id, scope_type, scope_id, content, provenance, created_at
                   FROM memory_items WHERE """ + " OR ".join("(scope_type=? AND scope_id=?)" for _ in scopes)
                   + " ORDER BY created_at DESC",
                tuple(value for pair in scopes for value in pair),
            ).fetchall()
        query_terms = set(re.findall(r"[\w-]{2,}", query.casefold()))
        ranked: list[tuple[float, int, dict[str, object]]] = []
        for row in rows:
            text = str(row["content"])
            terms = set(re.findall(r"[\w-]{2,}", text.casefold()))
            overlap = query_terms & terms
            if not overlap:
                continue
            score = len(overlap) / max(len(query_terms), 1)
            ranked.append((score, int(row["created_at"]), {
                "memory_id": row["memory_id"], "scope_type": row["scope_type"],
                "scope_id": row["scope_id"], "content": text,
                "provenance": row["provenance"], "created_at": row["created_at"],
                "score": round(score, 4),
            }))
        ranked.sort(key=lambda item: (item[0], item[1]), reverse=True)
        results: list[dict[str, object]] = []
        used_chars = 0
        for _, _, item in ranked:
            content = str(item["content"])
            remaining = max_chars - used_chars
            if remaining <= 0:
                break
            if len(content) > remaining:
                item["content"] = content[:remaining]
                item["truncated"] = True
            used_chars += len(str(item["content"]))
            results.append(item)
            if len(results) >= max_items:
                break
        return results

    def set_vault(self, path: Path) -> str:
        try:
            resolved = path.expanduser().resolve(strict=True)
        except (OSError, RuntimeError) as exc:
            raise MemoryError("obsidian_vault_not_found") from exc
        if not resolved.is_dir():
            raise MemoryError("obsidian_vault_not_directory")
        with connect(self.database_path) as connection:
            connection.execute(
                "INSERT INTO app_settings(key, value) VALUES ('obsidian_vault_path', ?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (str(resolved),)
            )
            connection.commit()
        return str(resolved)

    def export_markdown(self, memory_id: str) -> str:
        try:
            if str(uuid.UUID(memory_id)) != memory_id:
                raise ValueError
        except (ValueError, TypeError, AttributeError) as exc:
            raise MemoryError("memory_not_found") from exc
        with connect(self.database_path) as connection:
            vault_row = connection.execute(
                "SELECT value FROM app_settings WHERE key='obsidian_vault_path'"
            ).fetchone()
            item = connection.execute(
                "SELECT * FROM memory_items WHERE memory_id = ?", (memory_id,)
            ).fetchone()
        if vault_row is None:
            raise MemoryError("obsidian_vault_not_configured")
        if item is None:
            raise MemoryError("memory_not_found")
        vault = Path(vault_row["value"]).resolve(strict=True)
        target_dir = (vault / "KARDO" / "Memory").resolve()
        if not target_dir.is_relative_to(vault) or not vault.is_dir():
            raise MemoryError("obsidian_vault_path_invalid")
        target = target_dir / f"{memory_id}.md"
        target_dir.mkdir(parents=True, exist_ok=True)
        if target.exists():
            raise MemoryError("obsidian_export_exists")
        content = render_markdown(dict(item))
        try:
            with target.open("x", encoding="utf-8", newline="\n") as output:
                output.write(content)
        except FileExistsError as exc:
            raise MemoryError("obsidian_export_exists") from exc
        return str(target)


def render_markdown(item: dict[str, object]) -> str:
    metadata = {
        "kardo_memory_id": item["memory_id"], "scope_type": item["scope_type"],
        "scope_id": item["scope_id"], "provenance": item["provenance"],
    }
    lines = ["---"] + [f"{key}: {json.dumps(value, ensure_ascii=False)}" for key, value in metadata.items()]
    lines.extend(["---", "", "# KARDO Memory", "", str(item["content"]), ""])
    return "\n".join(lines)


def parse_markdown(source: str) -> dict[str, str]:
    if not isinstance(source, str) or not source.startswith("---\n"):
        raise MemoryError("obsidian_markdown_invalid")
    parts = source.split("---\n", 2)
    if len(parts) != 3:
        raise MemoryError("obsidian_markdown_invalid")
    metadata: dict[str, str] = {}
    try:
        for line in parts[1].splitlines():
            key, value = line.split(": ", 1)
            parsed = json.loads(value)
            if key not in {"kardo_memory_id", "scope_type", "scope_id", "provenance"} or not isinstance(parsed, str):
                raise ValueError
            metadata[key] = parsed
    except (ValueError, json.JSONDecodeError) as exc:
        raise MemoryError("obsidian_markdown_invalid") from exc
    content_parts = parts[2].split("\n# KARDO Memory\n\n", 1)
    if len(content_parts) != 2 or not all(key in metadata for key in (
        "kardo_memory_id", "scope_type", "scope_id", "provenance"
    )):
        raise MemoryError("obsidian_markdown_invalid")
    return {**metadata, "content": content_parts[1].rstrip("\n")}
