from __future__ import annotations

import os
import socket
import subprocess
import sys
import tempfile
import asyncio
import unittest
import json
import urllib.error
import urllib.request
from pathlib import Path

import httpx

from kardo_backend.app import create_app
from kardo_backend.config import Settings
from kardo_backend.database import MigrationError, connect, migrate
from kardo_backend.doctor import collect_diagnostics


class MigrationTests(unittest.TestCase):
    def test_empty_database_upgrades_to_current_schema_and_wal(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            database = Path(temporary) / "empty.sqlite3"
            self.assertEqual(migrate(database), 5)
            self.assertEqual(migrate(database), 5)
            with connect(database) as connection:
                self.assertEqual(connection.execute("PRAGMA journal_mode").fetchone()[0], "wal")
                self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 5)
                self.assertEqual(
                    connection.execute("SELECT COUNT(*) FROM schema_migrations").fetchone()[0], 5
                )

    def test_prior_version_upgrade_preserves_data(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            database = Path(temporary) / "prior.sqlite3"
            self.assertEqual(migrate(database, target_version=1), 1)
            with connect(database) as connection:
                connection.execute(
                    "INSERT INTO app_settings(key, value) VALUES (?, ?)",
                    ("theme", "system"),
                )
                connection.commit()
            self.assertEqual(migrate(database), 5)
            with connect(database) as connection:
                row = connection.execute(
                    "SELECT value, updated_at FROM app_settings WHERE key = ?", ("theme",)
                ).fetchone()
                self.assertEqual(row["value"], "system")
                self.assertTrue(row["updated_at"])

    def test_changed_applied_migration_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            database = Path(temporary) / "tampered.sqlite3"
            migrate(database)
            with connect(database) as connection:
                connection.execute(
                    "UPDATE schema_migrations SET checksum = ? WHERE version = 1", ("bad",)
                )
                connection.commit()
            with self.assertRaises(MigrationError):
                migrate(database)


class ApiTests(unittest.TestCase):
    def test_health_requires_authentication_and_doctor_is_read_only(self) -> None:
        asyncio.run(self._exercise_api())

    async def _exercise_api(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            database = Path(temporary) / "api.sqlite3"
            token = "unit-test-token-never-logged"
            app = create_app(Settings(database_path=database, api_token=token))
            async with app.router.lifespan_context(app):
                transport = httpx.ASGITransport(app=app)
                async with httpx.AsyncClient(
                    transport=transport, base_url="http://127.0.0.1:49173"
                ) as client:
                    self.assertEqual((await client.get("/health/live")).status_code, 200)
                    self.assertEqual((await client.get("/api/health")).status_code, 401)
                    self.assertEqual(
                        (
                            await client.get(
                                "/api/health", headers={"Authorization": "Bearer bad"}
                            )
                        ).status_code,
                        401,
                    )
                    headers = {"Authorization": f"Bearer {token}"}
                    response = await client.get("/api/health", headers=headers)
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(response.json()["schema_version"], 5)
                    before = database.stat().st_mtime_ns
                    doctor = await client.get("/api/doctor", headers=headers)
                    after = database.stat().st_mtime_ns
                    self.assertEqual(doctor.status_code, 200)
                    self.assertIn("python", doctor.json()["tools"])
                    self.assertEqual(before, after)


class ProcessLifecycleTests(unittest.TestCase):
    def test_backend_starts_on_loopback_and_stops(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            database = Path(temporary) / "lifecycle.sqlite3"
            token = "lifecycle-test-token"
            with socket.socket() as probe:
                probe.bind(("127.0.0.1", 0))
                port = probe.getsockname()[1]
            environment = os.environ.copy()
            environment["KARDO_DATABASE_PATH"] = str(database)
            environment["KARDO_API_TOKEN"] = token
            process = subprocess.Popen(
                [sys.executable, "-m", "kardo_backend", "--port", str(port)],
                cwd=Path(__file__).parents[1],
                env=environment,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
            )
            try:
                self.assertIsNotNone(process.stdout)
                ready = json.loads(process.stdout.readline())
                self.assertEqual(ready["event"], "ready")
                actual_port = int(ready["port"])
                self.assertGreater(actual_port, 0)
                unauthorized = urllib.request.Request(
                    f"http://127.0.0.1:{actual_port}/api/health"
                )
                with self.assertRaises(urllib.error.HTTPError) as error:
                    urllib.request.urlopen(unauthorized, timeout=2)
                self.assertEqual(error.exception.code, 401)
                authorized = urllib.request.Request(
                    f"http://127.0.0.1:{actual_port}/api/health",
                    headers={"Authorization": f"Bearer {token}"},
                )
                with urllib.request.urlopen(authorized, timeout=2) as response:
                    self.assertEqual(json.loads(response.read())["status"], "ok")
                self.assertIsNotNone(process.stdin)
                process.stdin.write("shutdown\n")
                process.stdin.flush()
                process.wait(timeout=5)
                self.assertEqual(process.returncode, 0)
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait(timeout=5)
                if process.stdin is not None:
                    process.stdin.close()
                if process.stdout is not None:
                    process.stdout.close()


if __name__ == "__main__":
    unittest.main()

