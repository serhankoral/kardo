from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import os
import re
import time
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from .database import connect
from .security import WorkspaceBoundary, redact_mapping
from .tasks import TaskError


class CodexProtocolError(RuntimeError):
    pass


@dataclass
class CodexAppServer:
    process: asyncio.subprocess.Process
    database_path: Path
    code_home: Path
    version: str
    timeout_seconds: float = 30.0

    def __post_init__(self) -> None:
        self._request_id = 0
        self._task_id: str | None = None
        self._turn_id: str | None = None
        self._events: deque[dict[str, object]] = deque()
        self._rpc_lock = asyncio.Lock()
        self._stderr_task = asyncio.create_task(self._drain_stderr())

    @classmethod
    async def start(
        cls,
        command: Sequence[str | Path],
        *,
        database_path: Path,
        code_home: Path,
        expected_version: str = "0.167.2",
        timeout_seconds: float = 30.0,
    ) -> "CodexAppServer":
        if not command or not Path(command[0]).is_absolute():
            raise CodexProtocolError("codex_executable_must_be_absolute")
        if not 1 <= timeout_seconds <= 300:
            raise CodexProtocolError("codex_timeout_out_of_range")
        home = code_home.expanduser().resolve()
        global_home = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")).expanduser().resolve()
        if home == global_home or home.is_relative_to(global_home) or global_home.is_relative_to(home):
            raise CodexProtocolError("codex_home_must_be_separate_from_user_home")
        home.mkdir(parents=True, exist_ok=True)
        environment = cls._isolated_environment(home)
        try:
            process = await asyncio.create_subprocess_exec(
                *(str(argument) for argument in command),
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=environment,
            )
        except OSError as exc:
            raise CodexProtocolError("codex_app_server_start_failed") from exc
        client = cls(process, database_path, home, "", timeout_seconds)
        try:
            initialized = await client._request(
                "initialize",
                {"clientInfo": {"name": "kardo", "title": "KARDO", "version": "0.1.0"}},
            )
            user_agent = initialized.get("userAgent")
            codex_home = initialized.get("codexHome")
            match = re.search(r"/(\d+\.\d+\.\d+)\s+\(", str(user_agent))
            if not match:
                raise CodexProtocolError("codex_version_unrecognized")
            version = match.group(1)
            if version != expected_version:
                raise CodexProtocolError("codex_version_unsupported")
            if not codex_home or Path(str(codex_home)).resolve() != home:
                raise CodexProtocolError("codex_home_isolation_failed")
            client.version = version
            await client._notify("initialized", {})
            return client
        except Exception:
            await client.close()
            raise

    async def start_thread(
        self, task_id: str, workspace: Path, *, lease_token: str, boundary: WorkspaceBoundary
    ) -> str:
        self._assert_task_lease(task_id, lease_token)
        if self._session(task_id) is not None:
            raise CodexProtocolError("codex_session_already_exists; use resume_thread")
        workspace = boundary.resolve(workspace, must_exist=True)
        if not workspace.is_dir():
            raise CodexProtocolError("codex_workspace_not_directory")
        response = await self._request(
            "thread/start",
            {"cwd": str(workspace.resolve()), "ephemeral": False},
        )
        thread = response.get("thread")
        thread_id = thread.get("id") if isinstance(thread, dict) else None
        if not isinstance(thread_id, str) or not thread_id:
            raise CodexProtocolError("codex_thread_id_missing")
        now = int(time.time())
        with connect(self.database_path) as connection:
            connection.execute(
                """INSERT INTO codex_sessions
                   (task_id, thread_id, workspace, codex_version, status, created_at, updated_at)
                   VALUES (?, ?, ?, ?, 'active', ?, ?)""",
                (task_id, thread_id, str(workspace.resolve()), self.version, now, now),
            )
            connection.commit()
        self._task_id = task_id
        return thread_id

    async def resume_thread(self, task_id: str, *, lease_token: str) -> str:
        session = self._session(task_id)
        if session is None:
            raise CodexProtocolError("codex_session_not_found")
        self._assert_task_lease(task_id, lease_token)
        if session["codex_version"] != self.version:
            raise CodexProtocolError("codex_session_version_mismatch")
        await self._request(
            "thread/resume",
            {"threadId": session["thread_id"], "cwd": session["workspace"]},
        )
        with connect(self.database_path) as connection:
            connection.execute(
                "UPDATE codex_sessions SET status = 'active', updated_at = ? WHERE task_id = ?",
                (int(time.time()), task_id),
            )
            connection.commit()
        self._task_id = task_id
        return session["thread_id"]

    async def start_turn(self, task_id: str, lease_token: str, prompt: str) -> str:
        self._assert_task_lease(task_id, lease_token)
        session = self._session(task_id)
        if session is None or session["status"] != "active":
            raise CodexProtocolError("codex_session_not_active")
        if not prompt.strip() or len(prompt.encode("utf-8")) > 1_000_000:
            raise CodexProtocolError("codex_prompt_invalid")
        with connect(self.database_path) as connection:
            turn_number = connection.execute(
                "SELECT COUNT(*) + 1 FROM codex_turns WHERE task_id = ?", (task_id,)
            ).fetchone()[0]
        response = await self._request(
            "turn/start",
            {
                "threadId": session["thread_id"],
                "input": [{"type": "text", "text": prompt}],
                "clientUserMessageId": f"kardo-{task_id}-{turn_number}",
            },
        )
        turn = response.get("turn")
        turn_id = turn.get("id") if isinstance(turn, dict) else None
        if not isinstance(turn_id, str) or not turn_id:
            raise CodexProtocolError("codex_turn_id_missing")
        now = int(time.time())
        with connect(self.database_path) as connection:
            connection.execute(
                """INSERT INTO codex_turns(turn_id, task_id, status, started_at)
                   VALUES (?, ?, 'running', ?)""",
                (turn_id, task_id, now),
            )
            connection.commit()
        self._task_id = task_id
        self._turn_id = turn_id
        return turn_id

    async def interrupt(self, task_id: str) -> None:
        session = self._session(task_id)
        if session is None or self._turn_id is None or self._task_id != task_id:
            raise CodexProtocolError("codex_turn_not_running")
        await self._request(
            "turn/interrupt",
            {"threadId": session["thread_id"], "turnId": self._turn_id},
        )

    async def next_event(self) -> dict[str, object]:
        if self._events:
            return self._events.popleft()
        while True:
            message = await self._read_message()
            if "id" in message and "method" in message:
                await self._deny_server_request(message)
                continue
            if "method" in message:
                event = {"method": message["method"], "params": message.get("params", {})}
                await self._persist_event(event)
                self._apply_lifecycle_event(event)
                return event

    async def close(self) -> None:
        if self.process.returncode is None:
            if self.process.stdin is not None:
                self.process.stdin.close()
            try:
                await asyncio.wait_for(self.process.wait(), timeout=5)
            except TimeoutError:
                self.process.terminate()
                try:
                    await asyncio.wait_for(self.process.wait(), timeout=5)
                except TimeoutError:
                    self.process.kill()
                    await self.process.wait()
        if hasattr(self, "_stderr_task"):
            self._stderr_task.cancel()
            try:
                await self._stderr_task
            except (asyncio.CancelledError, Exception):
                pass
        if self._task_id:
            with connect(self.database_path) as connection:
                connection.execute(
                    "UPDATE codex_sessions SET status = 'interrupted', updated_at = ? WHERE task_id = ? AND status = 'active'",
                    (int(time.time()), self._task_id),
                )
                connection.execute(
                    """UPDATE codex_turns SET status = 'interrupted', finished_at = ?
                       WHERE task_id = ? AND status = 'running'""",
                    (int(time.time()), self._task_id),
                )
                connection.commit()

    async def _request(self, method: str, params: dict[str, object]) -> dict[str, object]:
        async with self._rpc_lock:
            return await self._request_unlocked(method, params)

    async def _request_unlocked(self, method: str, params: dict[str, object]) -> dict[str, object]:
        self._request_id += 1
        request_id = self._request_id
        await self._write({"method": method, "id": request_id, "params": params})
        while True:
            message = await self._read_message()
            if message.get("id") == request_id:
                if "error" in message:
                    raise CodexProtocolError(f"codex_rpc_error:{method}")
                result = message.get("result")
                if not isinstance(result, dict):
                    raise CodexProtocolError(f"codex_rpc_invalid_result:{method}")
                return result
            if "method" in message and "id" in message:
                await self._deny_server_request(message)
            elif "method" in message:
                event = {"method": message["method"], "params": message.get("params", {})}
                await self._persist_event(event)
                self._apply_lifecycle_event(event)
                self._events.append(event)

    async def _notify(self, method: str, params: dict[str, object]) -> None:
        await self._write({"method": method, "params": params})

    async def _write(self, value: dict[str, object]) -> None:
        if self.process.stdin is None or self.process.returncode is not None:
            raise CodexProtocolError("codex_process_disconnected")
        self.process.stdin.write((json.dumps(value, separators=(",", ":")) + "\n").encode("utf-8"))
        await asyncio.wait_for(self.process.stdin.drain(), timeout=self.timeout_seconds)

    async def _read_message(self) -> dict[str, object]:
        if self.process.stdout is None:
            raise CodexProtocolError("codex_stdout_unavailable")
        try:
            line = await asyncio.wait_for(self.process.stdout.readline(), timeout=self.timeout_seconds)
        except TimeoutError as exc:
            raise CodexProtocolError("codex_response_timeout") from exc
        if not line:
            raise CodexProtocolError("codex_process_disconnected")
        try:
            value = json.loads(line)
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise CodexProtocolError("codex_protocol_invalid_json") from exc
        if not isinstance(value, dict):
            raise CodexProtocolError("codex_protocol_invalid_message")
        return value

    async def _deny_server_request(self, message: dict[str, object]) -> None:
        method = str(message.get("method", "unknown"))
        event = {"method": f"server_request:{method}", "params": message.get("params", {})}
        await self._persist_event(event)
        await self._write(
            {
                "id": message.get("id"),
                "error": {"code": -32001, "message": "KARDO user approval flow is not connected"},
            }
        )
        self._events.append({"method": "approval_required", "params": redact_mapping(event)})

    async def _persist_event(self, event: dict[str, object]) -> None:
        if self._task_id is None:
            return
        payload = json.dumps(redact_mapping(event.get("params", {})), ensure_ascii=False, separators=(",", ":"))
        if len(payload.encode("utf-8")) > 1_000_000:
            digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
            payload = json.dumps({"truncated": True, "sha256": digest})
        with connect(self.database_path) as connection:
            sequence = connection.execute(
                "SELECT COALESCE(MAX(sequence), 0) + 1 FROM codex_session_events WHERE task_id = ?",
                (self._task_id,),
            ).fetchone()[0]
            connection.execute(
                """INSERT INTO codex_session_events
                   (task_id, turn_id, sequence, method, payload_json, occurred_at)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (self._task_id, self._turn_id, sequence, str(event.get("method", "unknown")), payload, int(time.time())),
            )
            connection.commit()

    def _apply_lifecycle_event(self, event: dict[str, object]) -> None:
        if event.get("method") != "turn/completed" or self._turn_id is None:
            return
        params = event.get("params", {})
        turn = params.get("turn", {}) if isinstance(params, dict) else {}
        turn_status = turn.get("status", {}) if isinstance(turn, dict) else {}
        status_type = turn_status.get("type") if isinstance(turn_status, dict) else None
        status = "interrupted" if status_type == "interrupted" else "failed" if status_type == "failed" else "completed"
        error = turn.get("error") if isinstance(turn, dict) else None
        error_json = json.dumps(redact_mapping(error), ensure_ascii=False) if error else None
        with connect(self.database_path) as connection:
            connection.execute(
                "UPDATE codex_turns SET status = ?, finished_at = ?, error_json = ? WHERE turn_id = ?",
                (status, int(time.time()), error_json, self._turn_id),
            )
            if status in {"completed", "failed"}:
                connection.execute(
                    "UPDATE codex_sessions SET status = ?, updated_at = ? WHERE task_id = ?",
                    (status, int(time.time()), self._task_id),
                )
            connection.commit()
        if status != "running":
            self._turn_id = None

    def _assert_task_lease(self, task_id: str, lease_token: str | None = None) -> None:
        with connect(self.database_path) as connection:
            row = connection.execute(
                "SELECT status, lease_token, lease_expires_at FROM tasks WHERE task_id = ?", (task_id,)
            ).fetchone()
        if row is None:
            raise TaskError("task_not_found", status_code=404)
        if row["status"] != "running" or row["lease_expires_at"] <= int(time.time()):
            raise TaskError("task_lease_expired")
        if lease_token is not None and (not row["lease_token"] or not hmac.compare_digest(row["lease_token"], lease_token)):
            raise TaskError("task_lease_mismatch")

    def _session(self, task_id: str):
        with connect(self.database_path) as connection:
            return connection.execute("SELECT * FROM codex_sessions WHERE task_id = ?", (task_id,)).fetchone()

    async def _drain_stderr(self) -> None:
        if self.process.stderr is None:
            return
        while await self.process.stderr.readline():
            pass

    @staticmethod
    def _isolated_environment(code_home: Path) -> dict[str, str]:
        allowed = {
            "PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "LOCALAPPDATA",
            "APPDATA", "USERPROFILE", "HOME", "COMSPEC", "PATHEXT",
        }
        environment = {key: value for key, value in os.environ.items() if key.upper() in allowed}
        environment["CODEX_HOME"] = str(code_home)
        return environment
