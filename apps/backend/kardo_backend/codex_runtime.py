from __future__ import annotations

import asyncio
import json
import os
import shutil
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence
from urllib.parse import urlsplit

from .agent_roles import AgentRole
from .codex_adapter import CodexAppServer, CodexProtocolError, turn_status_type
from .database import connect
from .orchestration import PlanValidationError, ValidatedPlan, validate_planner_output
from .security import WorkspaceBoundary, redact_secrets


class CodexRuntimeError(RuntimeError):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class CodexExecutionResult:
    state: str
    turn_id: str | None
    output: str
    reason_code: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    process_evidence: dict[str, object] | None = None


def valid_token_count(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def is_executor_refusal(output: str) -> bool:
    normalized = output.casefold()
    return any(phrase in normalized for phrase in (
        "i can't execute this plan",
        "i cannot execute this plan",
        "i can't perform the requested changes",
        "i cannot perform the requested changes",
        "developer instruction restricts me to planning",
        "developer instructions restrict me to planning",
        "unable to complete:",
        "i can't complete the requested",
        "i cannot complete the requested",
        "no direct file byte-reading capability",
        "no files were created",
        "no file was written",
        "was blocked by execution policy before it ran",
        "blocked by policy",
        "command tool rejected the write command",
        "no file was created",
        "verification was not run",
        "task remains incomplete",
        "no changes were made",
    ))


def _ensure_isolated_keyring(code_home: Path) -> None:
    """Require OS credential storage for OAuth in Kardo's app-owned Codex home."""
    home = code_home.expanduser().resolve()
    home.mkdir(parents=True, exist_ok=True)
    config_path = home / "config.toml"
    if config_path.is_symlink():
        raise CodexRuntimeError("codex_config_path_rejected")
    if not config_path.exists():
        try:
            with config_path.open("x", encoding="utf-8", newline="\n") as stream:
                stream.write('cli_auth_credentials_store = "keyring"\n')
        except FileExistsError:
            pass
        except OSError as error:
            raise CodexRuntimeError("codex_credential_store_unavailable") from error
    try:
        raw = config_path.read_bytes()
        if len(raw) > 64_000:
            raise CodexRuntimeError("codex_config_too_large")
        config = tomllib.loads(raw.decode("utf-8"))
    except CodexRuntimeError:
        raise
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        raise CodexRuntimeError("codex_config_invalid") from error
    if config.get("cli_auth_credentials_store") != "keyring":
        raise CodexRuntimeError("codex_credential_store_must_use_keyring")


def discover_codex_command() -> tuple[str, ...] | None:
    """Prefer Kardo's pinned official runtime, then accept the supported global npm CLI."""
    packaged_dir = os.environ.get("KARDO_CODEX_RUNTIME_DIR")
    if packaged_dir:
        root = Path(packaged_dir).expanduser()
        try:
            root = root.resolve(strict=True)
            manifest = json.loads((root / "codex-package.json").read_text(encoding="utf-8"))
            executable = (root / "bin" / "codex-app-server.exe").resolve(strict=True)
        except (OSError, RuntimeError, UnicodeDecodeError, json.JSONDecodeError):
            return None
        if (
            not isinstance(manifest, dict)
            or not executable.is_file()
            or not executable.is_relative_to(root)
            or manifest.get("version") != "0.167.2"
            or manifest.get("target") != "x86_64-pc-windows-msvc"
            or manifest.get("variant") != "codex-app-server"
            or manifest.get("entrypoint") != "bin/codex-app-server.exe"
        ):
            return None
        return (str(executable),)

    node = shutil.which("node.exe") or shutil.which("node")
    app_data = os.environ.get("APPDATA")
    if not node or not app_data:
        return None
    codex_script = Path(app_data) / "npm" / "node_modules" / "@openai" / "codex" / "bin" / "codex.js"
    try:
        resolved_node = Path(node).resolve(strict=True)
        resolved_script = codex_script.resolve(strict=True)
    except (OSError, RuntimeError):
        return None
    if not resolved_node.is_file() or not resolved_script.is_file():
        return None
    return (str(resolved_node), str(resolved_script), "app-server")


class CodexPlannerRuntime:
    def __init__(self, database_path: Path, code_home: Path, command: Sequence[str] | None) -> None:
        self.database_path = database_path
        self.code_home = code_home
        self.command = tuple(command) if command else None
        self._lock = asyncio.Lock()

    async def plan(self, task_id: str, workspace: Path, prompt: str) -> ValidatedPlan:
        output = await self._structured_output(task_id, workspace, prompt, AgentRole.PLANNER)
        try:
            return validate_planner_output(output)
        except PlanValidationError as error:
            raise CodexRuntimeError("planner_output_invalid") from error

    async def consult(self, task_id: str, workspace: Path, prompt: str) -> dict[str, object]:
        output = await self._structured_output(task_id, workspace, prompt, AgentRole.CONSULTANT)
        if not isinstance(output, dict) or set(output) != {"overall_assessment", "findings"}:
            raise CodexRuntimeError("consultant_output_invalid")
        if output["overall_assessment"] not in {"pass", "needs_changes", "not_applicable"}:
            raise CodexRuntimeError("consultant_output_invalid")
        findings = output["findings"]
        if not isinstance(findings, list) or len(findings) > 100:
            raise CodexRuntimeError("consultant_output_invalid")
        for finding in findings:
            if not isinstance(finding, dict) or set(finding) != {
                "severity", "file", "line", "evidence", "recommendation"
            }:
                raise CodexRuntimeError("consultant_output_invalid")
            if finding["severity"] not in {"critical", "high", "medium", "low", "info"}:
                raise CodexRuntimeError("consultant_output_invalid")
            if not isinstance(finding["file"], str) or len(finding["file"]) > 1024:
                raise CodexRuntimeError("consultant_output_invalid")
            if finding["line"] is not None and (
                not isinstance(finding["line"], int) or isinstance(finding["line"], bool)
                or finding["line"] < 1
            ):
                raise CodexRuntimeError("consultant_output_invalid")
            if not isinstance(finding["evidence"], str) or len(finding["evidence"]) > 4000:
                raise CodexRuntimeError("consultant_output_invalid")
            if not isinstance(finding["recommendation"], str) or len(finding["recommendation"]) > 4000:
                raise CodexRuntimeError("consultant_output_invalid")
        return output

    async def execute(
        self, task_id: str, workspace: Path, lease_token: str, prompt: str,
        cancel_event: asyncio.Event, *, timeout_seconds: int = 600,
    ) -> CodexExecutionResult:
        """Run one explicitly leased Executor turn inside the Kardo-approved workspace sandbox."""
        if not self.command:
            raise CodexRuntimeError("codex_cli_not_found")
        if not isinstance(lease_token, str) or not lease_token:
            raise CodexRuntimeError("codex_execution_lease_required")
        if not isinstance(timeout_seconds, int) or isinstance(timeout_seconds, bool) or not 1 <= timeout_seconds <= 600:
            raise CodexRuntimeError("codex_timeout_out_of_range")
        if not prompt.strip() or len(prompt.encode("utf-8")) > 128_000:
            raise CodexRuntimeError("codex_prompt_invalid")
        boundary = WorkspaceBoundary(workspace)
        async with self._lock:
            try:
                _ensure_isolated_keyring(self.code_home)
                client = await CodexAppServer.start(
                    self.command, database_path=self.database_path,
                    code_home=self.code_home, timeout_seconds=90,
                )
            except CodexProtocolError as error:
                raise CodexRuntimeError(str(error)) from error
            try:
                account = await client.account_read()
                if account.get("requiresOpenaiAuth") is True and account.get("account") is None:
                    raise CodexRuntimeError("codex_login_required")
                with connect(self.database_path) as connection:
                    session = connection.execute(
                        "SELECT workspace, role FROM codex_sessions WHERE task_id=?", (task_id,)
                    ).fetchone()
                if session is None:
                    await client.start_thread(
                        task_id, boundary.root, lease_token=lease_token,
                        boundary=boundary, role=AgentRole.EXECUTOR,
                    )
                else:
                    if Path(session["workspace"]).resolve() != boundary.root:
                        raise CodexRuntimeError("codex_workspace_changed")
                    if session["role"] != AgentRole.EXECUTOR.value:
                        # Planner/consultant developer instructions persist on a Codex thread.
                        # Start a role-isolated Executor thread instead of trying to elevate it.
                        await client.start_thread(
                            task_id, boundary.root, lease_token=lease_token,
                            boundary=boundary, role=AgentRole.EXECUTOR, replace_existing=True,
                        )
                    else:
                        await client.resume_thread(
                            task_id, lease_token=lease_token, role=AgentRole.EXECUTOR
                        )
                turn_id = await client.start_turn(task_id, lease_token, prompt)
                await client.capture_process_snapshot("turn_running")
                output: list[str] = []
                output_bytes = 0
                cancel_sent = False
                reported_input_tokens: int | None = None
                reported_output_tokens: int | None = None
                deadline = asyncio.get_running_loop().time() + timeout_seconds
                while True:
                    if cancel_event.is_set() and not cancel_sent:
                        await client.interrupt(task_id)
                        cancel_sent = True
                    remaining = deadline - asyncio.get_running_loop().time()
                    if remaining <= 0:
                        if not cancel_sent:
                            await client.interrupt(task_id)
                            cancel_sent = True
                        return CodexExecutionResult(
                            "incomplete", turn_id, redact_secrets("".join(output)), "executor_timeout",
                            process_evidence=client.process_evidence,
                        )
                    try:
                        event = await asyncio.wait_for(client.next_event(), timeout=min(1.0, remaining))
                    except asyncio.TimeoutError:
                        await client.capture_process_snapshot("turn_running_poll")
                        if cancel_sent and cancel_event.is_set():
                            return CodexExecutionResult(
                                "cancelled", turn_id, redact_secrets("".join(output)), "executor_cancelled",
                                process_evidence=client.process_evidence,
                            )
                        continue
                    if event.get("method") == "item/agentMessage/delta":
                        params = event.get("params")
                        delta = params.get("delta") if isinstance(params, dict) else None
                        if isinstance(delta, str):
                            output_bytes += len(delta.encode("utf-8"))
                            if output_bytes > 64_000:
                                await client.interrupt(task_id)
                                return CodexExecutionResult(
                                    "incomplete", turn_id, redact_secrets("".join(output)), "executor_output_limit",
                                    process_evidence=client.process_evidence,
                                )
                            output.append(delta)
                    if event.get("method") == "thread/tokenUsage/updated":
                        params = event.get("params")
                        token_usage = params.get("tokenUsage") if isinstance(params, dict) else None
                        last = token_usage.get("last") if isinstance(token_usage, dict) else None
                        event_turn_id = params.get("turnId") if isinstance(params, dict) else None
                        if isinstance(last, dict) and event_turn_id == turn_id:
                            input_value = last.get("inputTokens")
                            output_value = last.get("outputTokens")
                            if valid_token_count(input_value) and valid_token_count(output_value):
                                reported_input_tokens = input_value
                                reported_output_tokens = output_value
                    if event.get("method") == "approval_required":
                        await client.interrupt(task_id)
                        return CodexExecutionResult(
                            "blocked", turn_id, redact_secrets("".join(output)), "codex_tool_approval_required",
                            process_evidence=client.process_evidence,
                        )
                    if event.get("method") != "turn/completed":
                        continue
                    params = event.get("params")
                    turn = params.get("turn") if isinstance(params, dict) else None
                    status = turn.get("status") if isinstance(turn, dict) else None
                    status_type = turn_status_type(status)
                    final_output = redact_secrets("".join(output))
                    if status_type == "completed" and is_executor_refusal(final_output):
                        return CodexExecutionResult(
                            "failed", turn_id, final_output, "executor_refused",
                            process_evidence=client.process_evidence,
                        )
                    return CodexExecutionResult(
                        "cancelled" if status_type == "interrupted" and cancel_event.is_set()
                        else "succeeded" if status_type == "completed" and not cancel_event.is_set()
                        else "failed" if status_type == "failed"
                        else "incomplete",
                        turn_id,
                        final_output,
                        None if status_type == "completed" else f"executor_turn_{status_type or 'unknown'}",
                        reported_input_tokens,
                        reported_output_tokens,
                        client.process_evidence,
                    )
            except (CodexProtocolError, TimeoutError, asyncio.TimeoutError) as error:
                raise CodexRuntimeError("codex_executor_request_failed") from error
            finally:
                await client.close()

    async def _structured_output(
        self, task_id: str, workspace: Path, prompt: str, role: AgentRole
    ) -> object:
        if not self.command:
            raise CodexRuntimeError("codex_cli_not_found")
        if len(prompt.encode("utf-8")) > 128_000:
            raise CodexRuntimeError("planner_prompt_too_large")
        boundary = WorkspaceBoundary(workspace)
        async with self._lock:
            try:
                _ensure_isolated_keyring(self.code_home)
                client = await CodexAppServer.start(
                    self.command,
                    database_path=self.database_path,
                    code_home=self.code_home,
                    timeout_seconds=90,
                )
            except CodexProtocolError as error:
                raise CodexRuntimeError(str(error)) from error
            try:
                account = await client._request("account/read", {"refreshToken": False})
                if account.get("requiresOpenaiAuth") is True and account.get("account") is None:
                    raise CodexRuntimeError("codex_login_required")
                with connect(self.database_path) as connection:
                    session = connection.execute(
                        "SELECT 1 FROM codex_sessions WHERE task_id=?", (task_id,)
                    ).fetchone()
                if session is None:
                    await client.start_thread(
                        task_id, boundary.root, lease_token=None, boundary=boundary, role=role
                    )
                else:
                    await client.resume_thread(task_id, lease_token=None, role=role)
                await client.start_turn(task_id, None, prompt)
                deltas: list[str] = []
                bytes_seen = 0
                while True:
                    event = await asyncio.wait_for(client.next_event(), timeout=120)
                    if event.get("method") == "item/agentMessage/delta":
                        params = event.get("params")
                        delta = params.get("delta") if isinstance(params, dict) else None
                        if isinstance(delta, str):
                            bytes_seen += len(delta.encode("utf-8"))
                            if bytes_seen > 64_000:
                                raise CodexRuntimeError("planner_output_too_large")
                            deltas.append(delta)
                    if event.get("method") == "turn/completed":
                        params = event.get("params")
                        turn = params.get("turn") if isinstance(params, dict) else None
                        status = turn.get("status") if isinstance(turn, dict) else None
                        status_type = turn_status_type(status)
                        if status_type != "completed":
                            raise CodexRuntimeError("planner_turn_not_completed")
                        break
                try:
                    output = json.loads("".join(deltas))
                except (json.JSONDecodeError, UnicodeDecodeError) as error:
                    raise CodexRuntimeError("planner_output_invalid_json") from error
                return output
            except (CodexProtocolError, TimeoutError, asyncio.TimeoutError) as error:
                raise CodexRuntimeError("codex_planner_request_failed") from error
            finally:
                await client.close()


class CodexAuthRuntime:
    """Owns an isolated-home Codex login flow; never reads or copies global auth files."""

    def __init__(self, database_path: Path, code_home: Path, command: Sequence[str] | None) -> None:
        self.database_path = database_path
        self.code_home = code_home
        self.command = tuple(command) if command else None
        self._lock = asyncio.Lock()
        self._client = None
        self._login_task: asyncio.Task[None] | None = None
        self._login_id: str | None = None
        self._login_url: str | None = None
        self._last_state: str | None = None

    async def status(self) -> dict[str, object]:
        if not self.command:
            return {"status": "unavailable", "reason_code": "codex_cli_not_found"}
        if self._login_task is not None and not self._login_task.done():
            return {"status": "pending", "login_id": self._login_id}
        async with self._lock:
            client = await self._start_client()
            try:
                account = await client.account_read()
            except CodexProtocolError as error:
                raise CodexRuntimeError("codex_auth_status_unavailable") from error
            finally:
                await client.close()
            account_info = account.get("account")
            connected = account.get("requiresOpenaiAuth") is not True or isinstance(account_info, dict)
            return {
                "status": "connected" if connected else (self._last_state or "signed_out"),
                "account_type": account_info.get("type") if isinstance(account_info, dict) else None,
                "reason_code": None if connected else "codex_login_required",
            }

    async def start_login(self) -> dict[str, object]:
        if not self.command:
            raise CodexRuntimeError("codex_cli_not_found")
        if self._login_task is not None and not self._login_task.done():
            return {"status": "pending", "login_id": self._login_id, "login_url": self._login_url}
        async with self._lock:
            client = await self._start_client()
            try:
                result = await client.account_login_start()
                login_id, login_url = result.get("loginId"), result.get("authUrl")
                if not isinstance(login_id, str) or not login_id or not isinstance(login_url, str):
                    raise CodexRuntimeError("codex_login_response_invalid")
                parsed = urlsplit(login_url)
                if (
                    parsed.scheme != "https"
                    or parsed.hostname not in {"auth.openai.com", "chatgpt.com"}
                    or parsed.username is not None
                    or parsed.password is not None
                    or parsed.port not in {None, 443}
                    or len(login_url) > 8192
                    or any(character.isspace() or ord(character) < 0x20 for character in login_url)
                ):
                    raise CodexRuntimeError("codex_login_url_rejected")
            except Exception:
                await client.close()
                raise
            self._client = client
            self._login_id = login_id
            self._login_url = login_url
            self._last_state = "pending"
            self._login_task = asyncio.create_task(self._wait_for_login(client, login_id))
            return {"status": "pending", "login_id": login_id, "login_url": login_url}

    async def close(self) -> None:
        task = self._login_task
        if task is not None and not task.done():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
        if self._client is not None:
            await self._client.close()
            self._client = None

    async def _start_client(self):
        try:
            _ensure_isolated_keyring(self.code_home)
            return await CodexAppServer.start(
                self.command or (), database_path=self.database_path,
                code_home=self.code_home, timeout_seconds=300,
            )
        except CodexProtocolError as error:
            raise CodexRuntimeError("codex_app_server_unavailable") from error

    async def _wait_for_login(self, client, login_id: str) -> None:
        try:
            deadline = asyncio.get_running_loop().time() + 600
            while asyncio.get_running_loop().time() < deadline:
                try:
                    event = await asyncio.wait_for(
                        client.next_event(),
                        timeout=max(1, deadline - asyncio.get_running_loop().time()),
                    )
                except CodexProtocolError as error:
                    if str(error) == "codex_response_timeout":
                        continue
                    raise
                params = event.get("params")
                if event.get("method") != "account/login/completed" or not isinstance(params, dict):
                    continue
                if params.get("loginId") != login_id:
                    continue
                self._last_state = "login_completed" if params.get("success") is True else "login_failed"
                break
            else:
                self._last_state = "login_expired"
        except (asyncio.TimeoutError, TimeoutError):
            self._last_state = "login_expired"
        except asyncio.CancelledError:
            self._last_state = "login_cancelled"
            raise
        except Exception:
            self._last_state = "login_failed"
        finally:
            await client.close()
            if self._client is client:
                self._client = None
            self._login_id = None
            self._login_url = None
