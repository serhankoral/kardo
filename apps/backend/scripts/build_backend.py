from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path


BACKEND_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = BACKEND_ROOT / "build" / "frozen-backend"
WORK_DIR = BACKEND_ROOT / "build" / "pyinstaller-work"
EXECUTABLE = OUTPUT_DIR / "kardo-backend.exe"


def main() -> int:
    if sys.platform != "win32" or sys.version_info[:2] != (3, 12):
        raise SystemExit("Build the backend sidecar with project Python 3.12 on Windows.")
    if not (BACKEND_ROOT / "kardo_backend" / "migrations").is_dir():
        raise SystemExit("Backend migration directory is missing.")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    command = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--clean",
        "--noconfirm",
        "--onefile",
        "--console",
        "--name",
        "kardo-backend",
        "--distpath",
        str(OUTPUT_DIR),
        "--workpath",
        str(WORK_DIR),
        "--specpath",
        str(WORK_DIR),
        "--collect-data",
        "kardo_backend",
        "--collect-all",
        "copilot",
        str(BACKEND_ROOT / "backend_entry.py"),
    ]
    subprocess.run(command, cwd=BACKEND_ROOT, check=True, timeout=900)
    if not EXECUTABLE.is_file():
        raise SystemExit("PyInstaller completed without producing the backend executable.")

    digest = hashlib.sha256(EXECUTABLE.read_bytes()).hexdigest()
    print(f"artifact={EXECUTABLE}")
    print(f"size_bytes={EXECUTABLE.stat().st_size}")
    print(f"sha256={digest}")
    print("signature=unsigned")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
