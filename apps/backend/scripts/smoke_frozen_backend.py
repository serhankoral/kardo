from __future__ import annotations

import json
import os
import queue
import subprocess
import tempfile
import threading
import urllib.request
from pathlib import Path


BACKEND_EXE = Path(__file__).resolve().parents[1] / "build" / "frozen-backend" / "kardo-backend.exe"
CODEX_RUNTIME = Path(__file__).resolve().parents[1] / "build" / "codex-runtime"


def main() -> int:
    if os.name != "nt":
        raise SystemExit("This smoke check must run on Windows.")
    if not BACKEND_EXE.is_file():
        raise SystemExit(f"Packaged backend is missing: {BACKEND_EXE}")

    temporary = Path(tempfile.mkdtemp(prefix="kardo-frozen-backend-"))
    environment = os.environ.copy()
    environment["KARDO_API_TOKEN"] = "packaged-backend-smoke-token"
    environment["KARDO_DATABASE_PATH"] = str(temporary / "kardo.sqlite3")
    environment["KARDO_CODEX_RUNTIME_DIR"] = str(CODEX_RUNTIME)
    process = subprocess.Popen(
        [str(BACKEND_EXE), "--port", "0"],
        cwd=temporary,
        env=environment,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        encoding="utf-8",
    )
    lines: queue.Queue[str | None] = queue.Queue()

    def read_ready_line() -> None:
        assert process.stdout is not None
        lines.put(process.stdout.readline())

    reader = threading.Thread(target=read_ready_line, daemon=True)
    reader.start()
    try:
        try:
            ready_line = lines.get(timeout=20)
        except queue.Empty as error:
            raise RuntimeError("Frozen backend did not emit readiness within 20 seconds.") from error
        ready = json.loads(ready_line)
        if ready.get("event") != "ready" or not isinstance(ready.get("port"), int):
            raise RuntimeError("Frozen backend emitted an invalid readiness event.")

        request = urllib.request.Request(f"http://127.0.0.1:{ready['port']}/health/live")
        with urllib.request.urlopen(request, timeout=5) as response:
            if response.status != 200:
                raise RuntimeError(f"Frozen backend health returned HTTP {response.status}.")

        codex_request = urllib.request.Request(
            f"http://127.0.0.1:{ready['port']}/api/codex/auth",
            headers={"Authorization": "Bearer packaged-backend-smoke-token"},
        )
        with urllib.request.urlopen(codex_request, timeout=30) as response:
            codex_status = json.loads(response.read().decode("utf-8"))
        if codex_status.get("status") == "unavailable" and codex_status.get("reason_code") == "codex_cli_not_found":
            raise RuntimeError("Frozen backend did not discover the bundled Codex App Server runtime.")

        if not (temporary / "kardo.sqlite3").is_file():
            raise RuntimeError("Frozen backend did not initialize its isolated database.")
        if process.stdin is None:
            raise RuntimeError("Frozen backend shutdown pipe is missing.")
        process.stdin.write("shutdown\n")
        process.stdin.flush()
        exit_code = process.wait(timeout=10)
        if exit_code != 0:
            raise RuntimeError(f"Frozen backend exited with code {exit_code}.")
        print("startup=PASS")
        print("loopback_health=PASS")
        print(f"bundled_codex_runtime_discovery=PASS ({codex_status.get('status')})")
        print("isolated_database=PASS")
        print("stdin_shutdown=PASS")
        print("exit_code=0")
        return 0
    finally:
        if process.poll() is None:
            if process.stdin is not None:
                try:
                    process.stdin.write("shutdown\n")
                    process.stdin.flush()
                    process.wait(timeout=5)
                except (BrokenPipeError, OSError, subprocess.TimeoutExpired):
                    process.kill()
                    process.wait(timeout=5)
        for stream in (process.stdin, process.stdout):
            if stream is not None:
                stream.close()
        reader.join(timeout=1)
        for child in temporary.iterdir():
            if child.is_file():
                child.unlink()
            elif child.is_dir():
                import shutil

                shutil.rmtree(child)
        temporary.rmdir()


if __name__ == "__main__":
    raise SystemExit(main())
