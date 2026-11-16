from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit


def default_data_dir() -> Path:
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        return Path(local_app_data) / "Kardo" / "data"
    return Path.home() / ".local" / "share" / "Kardo" / "data"


@dataclass(frozen=True)
class Settings:
    database_path: Path
    api_token: str
    cors_origins: tuple[str, ...] = (
        "tauri://localhost",
        "https://tauri.localhost",
        "http://localhost:1420",
        "http://127.0.0.1:1420",
    )

    def __post_init__(self) -> None:
        if not self.api_token or any(char.isspace() for char in self.api_token):
            raise ValueError("KARDO_API_TOKEN must be a non-empty, whitespace-free value")
        if not self.cors_origins or "*" in self.cors_origins:
            raise ValueError("CORS origins must be an explicit allowlist")
        for origin in self.cors_origins:
            parsed = urlsplit(origin)
            if (
                parsed.scheme not in {"http", "https", "tauri"}
                or not parsed.hostname
                or parsed.username is not None
                or parsed.password is not None
                or parsed.path not in {"", "/"}
                or parsed.query
                or parsed.fragment
            ):
                raise ValueError("Invalid CORS origin allowlist entry")

    @classmethod
    def from_environment(cls) -> "Settings":
        database_path = Path(
            os.environ.get("KARDO_DATABASE_PATH", default_data_dir() / "kardo.sqlite3")
        )
        token = os.environ.get("KARDO_API_TOKEN")
        if not token:
            # Useful for standalone development. The token remains process-local
            # and is deliberately never printed or persisted.
            import secrets

            token = secrets.token_urlsafe(32)
        return cls(database_path=database_path, api_token=token)
