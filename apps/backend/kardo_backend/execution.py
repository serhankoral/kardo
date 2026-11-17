from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from .security import ActionRequest, ActorKind, AuthorizationService, Capability, Principal


class ExecutionError(RuntimeError):
    def __init__(self, code: str, *, status_code: int = 422) -> None:
        super().__init__(code)
        self.code = code
        self.status_code = status_code


@dataclass(frozen=True)
class ExecutionCapabilities:
    windows: bool
    docker_cli: bool
    docker_daemon: bool
    wsl_cli: bool
    wsl_distros: tuple[str, ...]

    def as_dict(self) -> dict[str, object]:
        return {
            "windows": self.windows, "docker_cli": self.docker_cli,
            "docker_daemon": self.docker_daemon, "wsl_cli": self.wsl_cli,
            "wsl_distros": list(self.wsl_distros),
            "usable_wsl_distros": [item for item in self.wsl_distros if item.casefold() != "docker-desktop"],
        }


class ExecutionProviderSelector:
    def __init__(self, *, which=shutil.which, run=subprocess.run, platform=os.name) -> None:
        self.which = which
        self.run = run
        self.platform = platform

    def discover(self) -> ExecutionCapabilities:
        windows = self.platform == "nt"
        docker = self.which("docker") if windows else None
        wsl = self.which("wsl") if windows else None
        daemon = False
        if docker:
            try:
                result = self.run([docker, "version", "--format", "{{.Server.Version}}"],
                                  shell=False, capture_output=True, timeout=3, check=False)
                daemon = result.returncode == 0 and bool(result.stdout.strip())
            except (OSError, subprocess.TimeoutExpired):
                daemon = False
        distros: tuple[str, ...] = ()
        if wsl:
            try:
                result = self.run([wsl, "--list", "--quiet"], shell=False, capture_output=True,
                                  timeout=3, check=False)
                if result.returncode == 0:
                    raw = result.stdout
                    if b"\x00" in raw:
                        raw = raw.decode("utf-16-le", errors="replace").encode("utf-8")
                    distros = tuple(line.strip() for line in raw.decode("utf-8", errors="replace").splitlines()
                                    if line.strip())
            except (OSError, subprocess.TimeoutExpired):
                distros = ()
        return ExecutionCapabilities(windows, bool(docker), daemon, bool(wsl), distros)

    @staticmethod
    def select(capabilities: ExecutionCapabilities, *, preferred: str = "auto",
               requires_isolation: bool = False) -> dict[str, object]:
        if preferred not in {"auto", "windows", "docker", "wsl"}:
            raise ExecutionError("execution_provider_invalid")
        if requires_isolation and preferred in {"windows", "wsl"}:
            raise ExecutionError("requested_provider_does_not_meet_isolation_policy")
        if preferred == "windows":
            if not capabilities.windows:
                raise ExecutionError("windows_provider_unavailable", status_code=503)
            return {"provider": "windows", "available": True, "isolation": "process",
                    "reason": "explicit_windows_selection"}
        if preferred == "docker" or (preferred == "auto" and requires_isolation):
            if not capabilities.docker_daemon:
                raise ExecutionError("docker_unavailable_no_fallback", status_code=503)
            return {"provider": "docker", "available": True, "isolation": "container",
                    "reason": "explicit_or_required_container_isolation"}
        if preferred == "wsl":
            distros = capabilities.as_dict()["usable_wsl_distros"]
            if not distros:
                raise ExecutionError("wsl_user_distribution_unavailable", status_code=503)
            return {"provider": "wsl", "available": True, "isolation": "environment",
                    "reason": "explicit_wsl_selection", "distribution": distros[0]}
        if not capabilities.windows:
            raise ExecutionError("windows_provider_unavailable", status_code=503)
        return {"provider": "windows", "available": True, "isolation": "process",
                "reason": "baseline_default"}


def docker_run_arguments(workspace: Path, image: str, command: Iterable[str], *,
                         memory_limit: str = "2g", pids_limit: int = 256) -> list[str]:
    try:
        root = workspace.expanduser().resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise ExecutionError("execution_workspace_unavailable") from exc
    if not root.is_dir():
        raise ExecutionError("execution_workspace_not_directory")
    if (not isinstance(image, str) or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/:@-]{0,254}", image) is None
            or image.endswith(":latest") or image == "latest"):
        raise ExecutionError("execution_image_must_be_pinned")
    if memory_limit not in {"512m", "1g", "2g", "4g"} or not isinstance(pids_limit, int) or not 32 <= pids_limit <= 1024:
        raise ExecutionError("execution_resource_limit_invalid")
    arguments = list(command)
    if not arguments or any(not isinstance(arg, str) or "\x00" in arg or len(arg) > 4096 for arg in arguments):
        raise ExecutionError("execution_command_invalid")
    if "," in str(root):
        raise ExecutionError("execution_workspace_path_unsupported")
    return [
        "run", "--rm", "--pull=never", "--network=none", "--read-only",
        "--cap-drop=ALL", "--security-opt=no-new-privileges", "--pids-limit", str(pids_limit),
        # Bind mounts are writable by default; Docker's --mount syntax rejects `,rw`.
        "--memory", memory_limit, "--mount", f"type=bind,source={root},target=/workspace",
        "--workdir", "/workspace", image, *arguments,
    ]


@dataclass(frozen=True)
class DockerExecutionResult:
    returncode: int
    stdout: str
    stderr: str
    timed_out: bool = False
    cancelled: bool = False


def docker_execution_action(workspace: Path, image: str, command: Iterable[str], *,
                            timeout_seconds: float) -> ActionRequest:
    """Stable approval scope for the user-requested container operation."""
    try:
        root = workspace.expanduser().resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise ExecutionError("execution_workspace_unavailable") from exc
    args = tuple(command)
    if not args:
        raise ExecutionError("execution_command_invalid")
    return ActionRequest(
        capability=Capability.EXECUTE,
        operation="docker.run",
        resource=f"workspace:{root}",
        target=image,
        arguments=(f"timeout:{timeout_seconds:g}", *args),
    )


class DockerExecutionRunner:
    """Runs one approved, bounded Docker command and stops only its own container."""

    def __init__(self, docker_executable: Path, *, maximum_timeout_seconds: float = 60,
                 popen=subprocess.Popen, stop_run=subprocess.run, clock=time.monotonic,
                 poll_interval: float = 0.05) -> None:
        try:
            self.executable = docker_executable.expanduser().resolve(strict=True)
        except (OSError, RuntimeError) as exc:
            raise ExecutionError("docker_cli_unavailable", status_code=503) from exc
        if not self.executable.is_file():
            raise ExecutionError("docker_cli_unavailable", status_code=503)
        self.maximum_timeout_seconds = maximum_timeout_seconds
        self.popen = popen
        self.stop_run = stop_run
        self.clock = clock
        self.poll_interval = poll_interval

    def run(self, workspace: Path, image: str, command: Iterable[str], *, timeout_seconds: float,
            authorization: AuthorizationService, principal: Principal,
            approval_token: str | None, cancel_event: threading.Event | None = None) -> DockerExecutionResult:
        args = list(command)
        if not 0 < timeout_seconds <= self.maximum_timeout_seconds:
            raise ExecutionError("execution_timeout_out_of_range")
        base_args = docker_run_arguments(workspace, image, args)
        action = docker_execution_action(workspace, image, args, timeout_seconds=timeout_seconds)
        if principal.kind is not ActorKind.BACKEND:
            raise ExecutionError("execution_actor_denied", status_code=403)
        authorization.authorize(principal, action, approval_token=approval_token)

        root = workspace.expanduser().resolve(strict=True)
        safe_env = {k: v for k, v in os.environ.items()
                    if k.upper() in {"SYSTEMROOT", "WINDIR", "TEMP", "TMP", "PATH", "PATHEXT"}}
        with tempfile.TemporaryDirectory(prefix="kardo-docker-run-") as temporary:
            cidfile = Path(temporary) / "container.cid"
            argv = [str(self.executable), *base_args[:1], "--cidfile", str(cidfile), *base_args[1:]]
            started = self.clock()
            timed_out = cancelled = False
            output = {"stdout": bytearray(), "stderr": bytearray()}
            process = self.popen(argv, cwd=root, env=safe_env, shell=False,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE)

            def drain(stream, key: str) -> None:
                while True:
                    chunk = stream.read(8192)
                    if not chunk:
                        return
                    remaining = 65536 - len(output[key])
                    if remaining > 0:
                        output[key].extend(chunk[:remaining])

            readers = [threading.Thread(target=drain, args=(process.stdout, "stdout"), daemon=True),
                       threading.Thread(target=drain, args=(process.stderr, "stderr"), daemon=True)]
            for reader in readers:
                reader.start()
            while process.poll() is None:
                if cancel_event is not None and cancel_event.is_set():
                    cancelled = True
                    break
                if self.clock() - started >= timeout_seconds:
                    timed_out = True
                    break
                try:
                    process.wait(timeout=self.poll_interval)
                except subprocess.TimeoutExpired:
                    pass
            if timed_out or cancelled:
                try:
                    container_id = cidfile.read_text(encoding="ascii").strip()
                except (OSError, UnicodeError):
                    container_id = ""
                if re.fullmatch(r"[0-9a-fA-F]{12,64}", container_id):
                    try:
                        self.stop_run([str(self.executable), "stop", "--time", "1", container_id],
                                      shell=False, capture_output=True, timeout=3, check=False)
                    except (OSError, subprocess.TimeoutExpired):
                        pass
                if process.poll() is None:
                    process.terminate()
                    try:
                        process.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait(timeout=2)
            for reader in readers:
                reader.join(timeout=2)
            for stream in (process.stdout, process.stderr):
                if stream is not None:
                    stream.close()
            stdout_text = bytes(output["stdout"]).decode("utf-8", errors="replace")
            stderr_text = bytes(output["stderr"]).decode("utf-8", errors="replace")
            return DockerExecutionResult(
                returncode=int(process.returncode), stdout=stdout_text, stderr=stderr_text,
                timed_out=timed_out, cancelled=cancelled,
            )


def wsl_workspace_path(workspace: Path) -> str:
    try:
        path = workspace.expanduser().resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise ExecutionError("execution_workspace_unavailable") from exc
    if not path.is_dir() or not path.drive or path.drive[1:] != ":":
        raise ExecutionError("wsl_workspace_path_unsupported")
    drive = path.drive[0].lower()
    parts = [part for part in path.parts[1:] if part not in {"\\", "/"}]
    return "/mnt/" + drive + "/" + "/".join(parts)
