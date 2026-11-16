from __future__ import annotations

import shutil
import sqlite3
from pathlib import Path


def collect_diagnostics(database_path: Path) -> dict[str, object]:
    """Read-only capability checks; do not install, launch, or mutate tools."""
    tool_names = ("python", "node", "rustc", "codex", "omniroute", "ollama", "docker", "wsl")
    tools = {name: {"available": shutil.which(name) is not None} for name in tool_names}

    database: dict[str, object] = {"available": database_path.is_file()}
    if database_path.is_file():
        try:
            connection = sqlite3.connect(f"file:{database_path}?mode=ro", uri=True, timeout=1.0)
            try:
                database["schema_version"] = int(
                    connection.execute("PRAGMA user_version").fetchone()[0]
                )
                database["journal_mode"] = str(
                    connection.execute("PRAGMA journal_mode").fetchone()[0]
                ).lower()
            finally:
                connection.close()
        except sqlite3.Error:
            database["readable"] = False
        else:
            database["readable"] = True
    return {"tools": tools, "database": database}
