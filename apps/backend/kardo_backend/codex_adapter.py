from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import os
import re
import time
from datetime import datetime, timezone
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from .agent_roles import AgentRole, role_policy, turn_approval_policy, turn_sandbox_policy
from .database import connect
from .process_lifecycle import close_owned_descendants, process_creation_time, process_tree_snapshot
from .security import SecurityError, WorkspaceBoundary, redact_mapping
from .tasks import TaskError


class CodexProtocolError(RuntimeError):
    pass


def turn_status_type(status: object) -> str | None:
    """Normalize Codex App Server's string status and object status shapes."""
    if isinstance(status, str):
        return status
    if isinstance(status, dict):
        value = status.get("type")
        return value if isinstance(value, str) else None
    return None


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
        self._lease_token: str | None = None
        self._events: deque[dict[str, object]] = deque()
        self._rpc_lock = asyncio.Lock()
        self._stderr_task = asyncio.create_task(self._drain_stderr())
        self.process_creation_time = process_creation_time(self.process.pid)
        self.process_evidence: dict[str, object] = {
            "root_pid": self.process.pid,
            "root_creation_time": self.process_creation_time if self.process_creation_time is not None else "UNKNOWN",
            "root_return_code": "pending",
            "descendant_cleanup": {"status": "pending", "observed": [], "remaining": []},
            "clean_close": False,
            "snapshots": [],
        }

    async def capture_process_snapshot(self, stage: str) -> None:
        snapshot = await asyncio.to_thread(
            process_tree_snapshot, self.process.pid, self.process_creation_time,
        )
        records = self.process_evidence.setdefault("snapshots", [])
        if isinstance(records, list):
            records.append({
                "stage": stage,
                "captured_at": datetime.now(timezone.utc).isoformat(),
                **snapshot,
            })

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
        self, task_id: str, workspace: Path, *, lease_token: str | None, boundary: WorkspaceBoundary,
        role: AgentRole | str = AgentRole.EXECUTOR,
        replace_existing: bool = False,
    ) -> str:
        try:
            selected_role = role if isinstance(role, AgentRole) else AgentRole(role)
        except (TypeError, ValueError) as exc:
            raise CodexProtocolError("codex_role_invalid") from exc
        self._assert_task_access(task_id, lease_token, read_only=selected_role is not AgentRole.EXECUTOR)
        existing_session = self._session(task_id)
        if existing_session is not None and not replace_existing:
            raise CodexProtocolError("codex_session_already_exists; use resume_thread")
        workspace = boundary.resolve(workspace, must_exist=True)
        if not workspace.is_dir():
            raise CodexProtocolError("codex_workspace_not_directory")
        try:
            policy = role_policy(selected_role)
        except ValueError as exc:
            raise CodexProtocolError("codex_role_invalid") from exc
        response = await self._request(
            "thread/start",
            {
                "cwd": str(workspace.resolve()), "ephemeral": False,
                "sandbox": "read-only", "approvalPolicy": "on-request",
                "developerInstructions": policy.developer_instructions,
            },
        )
        thread = response.get("thread")
        thread_id = thread.get("id") if isinstance(thread, dict) else None
        if not isinstance(thread_id, str) or not thread_id:
            raise CodexProtocolError("codex_thread_id_missing")
        now = int(time.time())
        with connect(self.database_path) as connection:
            if existing_session is None:
                connection.execute(
                    """INSERT INTO codex_sessions
                       (task_id, thread_id, workspace, codex_version, status, created_at, updated_at, role)
                       VALUES (?, ?, ?, ?, 'active', ?, ?, ?)""",
                    (task_id, thread_id, str(workspace.resolve()), self.version, now, now, policy.role.value),
                )
            else:
                connection.execute(
                    """UPDATE codex_sessions SET thread_id=?, workspace=?, codex_version=?, status='active',
                       updated_at=?, role=? WHERE task_id=?""",
                    (thread_id, str(workspace.resolve()), self.version, now, policy.role.value, task_id),
                )
            connection.commit()
        self._task_id = task_id
        return thread_id

    async def resume_thread(
        self, task_id: str, *, lease_token: str | None, role: AgentRole | str | None = None
    ) -> str:
        session = self._session(task_id)
        if session is None:
            raise CodexProtocolError("codex_session_not_found")
        if session["codex_version"] != self.version:
            raise CodexProtocolError("codex_session_version_mismatch")
        try:
            policy = role_policy(role or session["role"])
        except ValueError as exc:
            raise CodexProtocolError("codex_role_invalid") from exc
        self._assert_task_access(task_id, lease_token, read_only=policy.role is not AgentRole.EXECUTOR)
        await self._request(
            "thread/resume",
            {
                "threadId": session["thread_id"], "cwd": session["workspace"],
                "sandbox": "read-only", "approvalPolicy": "on-request",
                "developerInstructions": policy.developer_instructions,
            },
        )
        with connect(self.database_path) as connection:
            connection.execute(
                "UPDATE codex_sessions SET status = 'active', updated_at = ?, role = ? WHERE task_id = ?",
                (int(time.time()), policy.role.value, task_id),
            )
            connection.commit()
        self._task_id = task_id
        return session["thread_id"]

    async def start_turn(self, task_id: str, lease_token: str | None, prompt: str) -> str:
        session = self._session(task_id)
        if session is None or session["status"] != "active":
            raise CodexProtocolError("codex_session_not_active")
        try:
            role_policy(session["role"])
        except ValueError as exc:
            raise CodexProtocolError("codex_role_invalid") from exc
        self._assert_task_access(
            task_id,
            lease_token,
            read_only=session["role"] in {AgentRole.CONSULTANT.value, AgentRole.PLANNER.value},
        )
        if not prompt.strip() or len(prompt.encode("utf-8")) > 1_000_000:
            raise CodexProtocolError("codex_prompt_invalid")
        with connect(self.database_path) as connection:
            role = connection.execute(
                "SELECT role FROM codex_sessions WHERE task_id = ?", (task_id,)
            ).fetchone()[0]
            turn_number = connection.execute(
                "SELECT COUNT(*) + 1 FROM codex_turns WHERE task_id = ?", (task_id,)
            ).fetchone()[0]
        try:
            policy = role_policy(role)
        except ValueError as exc:
            raise CodexProtocolError("codex_role_invalid") from exc
        turn_params: dict[str, object] = {
                "threadId": session["thread_id"],
                "input": [{"type": "text", "text": prompt}],
                "clientUserMessageId": f"kardo-{task_id}-{turn_number}",
                "approvalPolicy": turn_approval_policy(policy.role),
                "sandboxPolicy": turn_sandbox_policy(policy.role, Path(session["workspace"])),
        }
        if policy.output_schema is not None:
            turn_params["outputSchema"] = policy.output_schema
        self._lease_token = lease_token
        response = await self._request("turn/start", turn_params)
        turn = response.get("turn")
        turn_id = turn.get("id") if isinstance(turn, dict) else None
        if not isinstance(turn_id, str) or not turn_id:
            raise CodexProtocolError("codex_turn_id_missing")
        now = int(time.time())
        with connect(self.database_path) as connection:
            connection.execute(
                """INSERT INTO codex_turns(turn_id, task_id, status, started_at, role)
                   VALUES (?, ?, 'running', ?, ?)""",
                (turn_id, task_id, now, policy.role.value),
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
                await self._handle_server_request(message)
                if self._events:
                    return self._events.popleft()
                continue
            if "method" in message:
                event = {"method": message["method"], "params": message.get("params", {})}
                await self._persist_event(event)
                self._apply_lifecycle_event(event)
                return event

    async def close(self) -> None:
        await self.capture_process_snapshot("before_root_shutdown")
        initial_tree = await asyncio.to_thread(
            process_tree_snapshot, self.process.pid, self.process_creation_time,
        )
        root_forced_termination = False
        if self.process.returncode is None:
            if self.process.stdin is not None:
                self.process.stdin.close()
            try:
                await asyncio.wait_for(self.process.wait(), timeout=5)
            except TimeoutError:
                root_forced_termination = True
                self.process.terminate()
                try:
                    await asyncio.wait_for(self.process.wait(), timeout=5)
                except TimeoutError:
                    self.process.kill()
                    await self.process.wait()
        later_tree = await asyncio.to_thread(
            process_tree_snapshot, self.process.pid, self.process_creation_time,
        )
        observed = list(initial_tree.get("descendants", []))
        if later_tree.get("status") == "captured":
            observed.extend(later_tree.get("descendants", []))
        cleanup = await asyncio.to_thread(
            close_owned_descendants,
            self.process.pid,
            self.process_creation_time,
            observed,
        )
        root_exited = self.process.returncode is not None
        self.process_evidence.update({
            "root_return_code": self.process.returncode if root_exited else "UNKNOWN",
            "root_exit_verified": root_exited,
            "root_forced_termination": root_forced_termination,
            "initial_tree_status": initial_tree.get("status", "unknown"),
            "descendant_cleanup": cleanup,
            "clean_close": bool(
                root_exited and not root_forced_termination
                and cleanup.get("status") == "closed"
                and not cleanup.get("terminated_pids")
            ),
        })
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

    async def account_read(self) -> dict[str, object]:
        return await self._request("account/read", {"refreshToken": False})

    async def account_login_start(self) -> dict[str, object]:
        return await self._request("account/login/start", {"type": "chatgpt"})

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
                await self._handle_server_request(message)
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

    async def _handle_server_request(self, message: dict[str, object]) -> None:
        method = str(message.get("method", "unknown"))
        params = message.get("params")
        params = params if isinstance(params, dict) else {}
        if method == "item/commandExecution/requestApproval" and self._scoped_executor_request(params):
            summary = self._approval_event_summary(params, decision="accept", reason_code=None)
            await self._persist_event({"method": f"server_request:{method}", "params": summary})
            await self._write({"id": message.get("id"), "result": {"decision": "accept"}})
            return

        reason = (
            "codex_command_approval_out_of_scope"
            if method == "item/commandExecution/requestApproval"
            else "codex_user_approval_flow_not_connected"
        )
        await self._persist_event({
            "method": f"server_request:{method}",
            "params": self._approval_event_summary(params, decision="deny", reason_code=reason),
        })
        await self._write(
            {
                "id": message.get("id"),
                "error": {"code": -32001, "message": "KARDO approval scope rejected this request"},
            }
        )
        self._events.append({"method": "approval_required", "params": {"reason_code": reason}})

    def _scoped_executor_request(self, params: dict[str, object]) -> bool:
        task_id = self._task_id
        if task_id is None or self._turn_id is None or self._lease_token is None:
            return False
        if params.get("kind") != "command" or params.get("turnId") != self._turn_id:
            return False
        if params.get("threadId") is None or params.get("availableDecisions") is None:
            return False
        if not isinstance(params["availableDecisions"], list) or "accept" not in params["availableDecisions"]:
            return False
        session = self._session(task_id)
        if (
            session is None
            or session["role"] != AgentRole.EXECUTOR.value
            or session["status"] != "active"
            or params.get("threadId") != session["thread_id"]
        ):
            return False
        try:
            self._assert_task_access(task_id, self._lease_token, read_only=False)
            cwd = params.get("cwd")
            if not isinstance(cwd, str) or not cwd:
                return False
            workspace = WorkspaceBoundary(Path(session["workspace"]))
            return workspace.resolve(cwd, must_exist=True).is_dir()
        except (SecurityError, TaskError, OSError, ValueError):
            return False

    @staticmethod
    def _approval_event_summary(
        params: dict[str, object], *, decision: str, reason_code: str | None
    ) -> dict[str, object]:
        summary: dict[str, object] = {
            "decision": decision,
            "workspace_cwd": bool(params.get("cwd")),
        }
        for key in ("kind", "threadId", "turnId", "itemId"):
            value = params.get(key)
            if isinstance(value, str) and len(value) <= 256:
                summary[key] = value
        if reason_code is not None:
            summary["reason_code"] = reason_code
        return summary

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
        turn_status = turn.get("status") if isinstance(turn, dict) else None
        status_type = turn_status_type(turn_status)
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

    def _assert_task_access(
        self, task_id: str, lease_token: str | None, *, read_only: bool
    ) -> None:
        with connect(self.database_path) as connection:
            row = connection.execute(
                "SELECT status, lease_token, lease_expires_at FROM tasks WHERE task_id = ?", (task_id,)
            ).fetchone()
        if row is None:
            raise TaskError("task_not_found", status_code=404)
        if lease_token is None:
            if read_only and row["status"] in {"queued", "paused"}:
                return
            raise TaskError("task_lease_required")
        if row["status"] != "running" or not row["lease_expires_at"] or row["lease_expires_at"] <= int(time.time()):
            raise TaskError("task_lease_expired")
        if not row["lease_token"] or not hmac.compare_digest(row["lease_token"], lease_token):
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
            "KARDO_CODEX_RUNTIME_DIR",
        }
        environment = {key: value for key, value in os.environ.items() if key.upper() in allowed}
        runtime_dir = environment.get("KARDO_CODEX_RUNTIME_DIR")
        if runtime_dir:
            root = Path(runtime_dir).resolve()
            runtime_paths = [root / "bin", root / "codex-path", root / "codex-resources"]
            existing_paths = [str(path) for path in runtime_paths if path.is_dir()]
            if existing_paths:
                current_path = environment.get("PATH", "")
                environment["PATH"] = os.pathsep.join([*existing_paths, current_path]).rstrip(os.pathsep)
                environment["KARDO_CODEX_RUNTIME_DIR"] = str(root)
        environment["CODEX_HOME"] = str(code_home)
        return environment
