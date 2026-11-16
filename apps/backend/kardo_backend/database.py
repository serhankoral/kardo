from __future__ import annotations

import hashlib
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from importlib.resources import files
from pathlib import Path
from typing import Iterator


class MigrationError(RuntimeError):
    """The database cannot safely be upgraded to this application version."""


@dataclass(frozen=True)
class Migration:
    version: int
    name: str
    sql: str

    @property
    def checksum(self) -> str:
        return hashlib.sha256(self.sql.encode("utf-8")).hexdigest()


def migrations() -> tuple[Migration, ...]:
    folder = files("kardo_backend").joinpath("migrations")
    found: list[Migration] = []
    for entry in sorted(folder.iterdir(), key=lambda item: item.name):
        if not entry.name.endswith(".sql"):
            continue
        prefix, _, _ = entry.name.partition("_")
        try:
            version = int(prefix)
        except ValueError as exc:
            raise MigrationError(f"Invalid migration filename: {entry.name}") from exc
        found.append(Migration(version, entry.name, entry.read_text(encoding="utf-8").strip()))
    versions = [migration.version for migration in found]
    if versions != list(range(1, len(versions) + 1)):
        raise MigrationError("Migration versions must be contiguous and start at 1")
    return tuple(found)


def _execute_migration(connection: sqlite3.Connection, source: str) -> None:
    """Execute complete statements while preserving the caller's transaction."""
    statement = ""
    for character in source:
        statement += character
        if character == ";" and sqlite3.complete_statement(statement):
            if statement.strip():
                connection.execute(statement)
            statement = ""
    if statement.strip():
        raise MigrationError("Migration contains an incomplete SQL statement")


@contextmanager
def connect(database_path: Path) -> Iterator[sqlite3.Connection]:
    database_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(database_path, timeout=5.0)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys=ON")
    connection.execute("PRAGMA busy_timeout=5000")
    try:
        yield connection
    finally:
        connection.close()


def migrate(database_path: Path, *, target_version: int | None = None) -> int:
    """Apply checksummed, ordered migrations and keep SQLite in WAL mode."""
    all_migrations = migrations()
    target = len(all_migrations) if target_version is None else target_version
    if target < 0 or target > len(all_migrations):
        raise MigrationError(f"Unsupported target migration version: {target}")

    with connect(database_path) as connection:
        mode = connection.execute("PRAGMA journal_mode=WAL").fetchone()[0]
        if str(mode).lower() != "wal":
            raise MigrationError(f"Could not enable WAL mode; SQLite returned {mode!r}")

        connection.execute("BEGIN EXCLUSIVE")
        try:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS schema_migrations (
                    version INTEGER PRIMARY KEY NOT NULL,
                    name TEXT NOT NULL,
                    checksum TEXT NOT NULL,
                    applied_at TEXT NOT NULL
                )"""
            )
            current = int(connection.execute("PRAGMA user_version").fetchone()[0])
            if current > len(all_migrations):
                raise MigrationError(
                    f"Database schema {current} is newer than supported schema {len(all_migrations)}"
                )

            for migration in all_migrations:
                applied = connection.execute(
                    "SELECT checksum FROM schema_migrations WHERE version = ?",
                    (migration.version,),
                ).fetchone()
                if migration.version <= current:
                    if applied is None or applied["checksum"] != migration.checksum:
                        raise MigrationError(
                            f"Applied migration {migration.version} is missing or has changed"
                        )
                    continue
                if migration.version > target:
                    break

                _execute_migration(connection, migration.sql)
                connection.execute(
                    """INSERT INTO schema_migrations(version, name, checksum, applied_at)
                       VALUES (?, ?, ?, ?)""",
                    (
                        migration.version,
                        migration.name,
                        migration.checksum,
                        datetime.now(timezone.utc).isoformat(),
                    ),
                )
                current = migration.version
                connection.execute(f"PRAGMA user_version={current}")
            connection.commit()
            return current
        except Exception:
            connection.rollback()
            raise
