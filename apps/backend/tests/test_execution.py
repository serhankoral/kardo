from __future__ import annotations

import subprocess
import tempfile
import threading
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import Mock

from kardo_backend.execution import (
    ExecutionCapabilities,
    ExecutionError,
    ExecutionProviderSelector,
    DockerExecutionRunner,
    docker_execution_action,
    docker_run_arguments,
    wsl_workspace_path,
)
from kardo_backend.database import migrate
from kardo_backend.security import ActorKind, AuthorizationService, Principal


class ExecutionProviderTests(unittest.TestCase):
    def test_discovery_checks_only_capabilities_and_does_not_install(self) -> None:
        calls = []

        def run(args, **kwargs):
            calls.append(args)
            if args[1] == "version":
                return subprocess.CompletedProcess(args, 0, b"29.9.2", b"")
            return subprocess.CompletedProcess(args, 0, "Ubuntu\r\ndocker-desktop\r\n".encode("utf-16-le"), b"")

        selector = ExecutionProviderSelector(which=lambda name: f"C:/tools/{name}.exe", run=run, platform="nt")
        capabilities = selector.discover()
        self.assertTrue(capabilities.docker_daemon)
        self.assertEqual(capabilities.wsl_distros, ("Ubuntu", "docker-desktop"))
        self.assertEqual([call[1] for call in calls], ["version", "--list"])

    def test_missing_optional_provider_fails_without_windows_fallback_for_explicit_choice(self) -> None:
        capabilities = ExecutionCapabilities(True, True, False, True, ("docker-desktop",))
        self.assertEqual(ExecutionProviderSelector.select(capabilities)["provider"], "windows")
        with self.assertRaisesRegex(ExecutionError, "docker_unavailable_no_fallback"):
            ExecutionProviderSelector.select(capabilities, preferred="docker")
        with self.assertRaisesRegex(ExecutionError, "docker_unavailable_no_fallback"):
            ExecutionProviderSelector.select(capabilities, requires_isolation=True)
        with self.assertRaisesRegex(ExecutionError, "wsl_user_distribution_unavailable"):
            ExecutionProviderSelector.select(
                ExecutionCapabilities(True, False, False, True, ("docker-desktop",)), preferred="wsl"
            )
        with self.assertRaisesRegex(ExecutionError, "requested_provider_does_not_meet_isolation_policy"):
            ExecutionProviderSelector.select(
                ExecutionCapabilities(True, False, False, True, ("Ubuntu",)),
                preferred="wsl", requires_isolation=True,
            )

    def test_docker_command_is_pinned_scoped_and_network_isolated(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            args = docker_run_arguments(root, "registry.invalid/tool:1.2.3", ["pytest", "-q"])
            self.assertIn("--pull=never", args)
            self.assertIn("--network=none", args)
            self.assertIn("--read-only", args)
            mount = args[args.index("--mount") + 1]
            self.assertEqual(mount, f"type=bind,source={root.resolve()},target=/workspace")
            self.assertEqual(args[-2:], ["pytest", "-q"])
            with self.assertRaisesRegex(ExecutionError, "execution_image_must_be_pinned"):
                docker_run_arguments(root, "tool:latest", ["run"])

    def test_timeouts_and_unsupported_commands_fail_closed(self) -> None:
        selector = ExecutionProviderSelector(
            which=lambda name: f"{name}.exe",
            run=Mock(side_effect=subprocess.TimeoutExpired("docker", 3)),
            platform="nt",
        )
        self.assertFalse(selector.discover().docker_daemon)
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(ExecutionError, "execution_command_invalid"):
                docker_run_arguments(Path(temporary), "tool:1.0", [])

    def test_wsl_path_maps_only_existing_windows_workspace(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary).resolve()
            mapped = wsl_workspace_path(path)
            self.assertTrue(mapped.startswith("/mnt/"))
            self.assertNotEqual(mapped, "/")

    def test_docker_runner_requires_exact_one_use_approval_and_returns_bounded_output(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            database = root / "security.sqlite3"
            migrate(database)
            auth = AuthorizationService(database)
            resource = f"workspace:{root.resolve()}"
            user = Principal(ActorKind.USER, frozenset({resource}))
            backend = Principal(ActorKind.BACKEND, frozenset({resource}))
            executable = root / "docker.exe"
            executable.write_bytes(b"test stub")
            command = ["node", "-e", "console.log('safe')"]
            action = docker_execution_action(root, "mcr.microsoft.com/playwright:v1.55.0-noble",
                                            command, timeout_seconds=5)
            approval = auth.issue_approval(user, action)

            class FakeProcess:
                returncode = 0
                def __init__(self, argv, **kwargs):
                    self.argv = argv
                    self.stdout = BytesIO(b"safe output\n")
                    self.stderr = BytesIO(b"")
                def poll(self): return self.returncode
                def wait(self, timeout=None): return self.returncode

            runner = DockerExecutionRunner(executable, popen=FakeProcess)
            result = runner.run(root, "mcr.microsoft.com/playwright:v1.55.0-noble", command,
                                timeout_seconds=5, authorization=auth, principal=backend,
                                approval_token=approval.token)
            self.assertEqual(result.returncode, 0)
            self.assertEqual(result.stdout, "safe output\n")
            with self.assertRaisesRegex(Exception, "approval_replayed"):
                runner.run(root, "mcr.microsoft.com/playwright:v1.55.0-noble", command,
                           timeout_seconds=5, authorization=auth, principal=backend,
                           approval_token=approval.token)

    def test_docker_runner_cancellation_stops_only_cid_from_its_cidfile(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            database = root / "security.sqlite3"
            migrate(database)
            auth = AuthorizationService(database)
            resource = f"workspace:{root.resolve()}"
            user = Principal(ActorKind.USER, frozenset({resource}))
            backend = Principal(ActorKind.BACKEND, frozenset({resource}))
            executable = root / "docker.exe"
            executable.write_bytes(b"test stub")
            image = "mcr.microsoft.com/playwright:v1.55.0-noble"
            command = ["node", "-e", "setInterval(()=>{},1000)"]
            approval = auth.issue_approval(
                user, docker_execution_action(root, image, command, timeout_seconds=5))
            cancel = threading.Event()
            stopped = []

            class FakeProcess:
                returncode = None
                def __init__(self, argv, **kwargs):
                    cid_path = Path(argv[argv.index("--cidfile") + 1])
                    cid_path.write_text("a" * 64, encoding="ascii")
                    self.stdout = BytesIO(b"")
                    self.stderr = BytesIO(b"")
                def poll(self): return self.returncode
                def wait(self, timeout=None):
                    if self.returncode is None:
                        cancel.set()
                        raise subprocess.TimeoutExpired("docker", timeout)
                    return self.returncode
                def terminate(self): self.returncode = -15
                def kill(self): self.returncode = -9

            runner = DockerExecutionRunner(executable, popen=FakeProcess,
                                           stop_run=lambda argv, **kwargs: stopped.append(argv))
            result = runner.run(root, image, command, timeout_seconds=5, authorization=auth,
                                principal=backend, approval_token=approval.token,
                                cancel_event=cancel)
            self.assertTrue(result.cancelled)
            self.assertEqual(stopped[0][-1], "a" * 64)
            self.assertEqual(stopped[0][1:4], ["stop", "--time", "1"])


if __name__ == "__main__":
    unittest.main()
