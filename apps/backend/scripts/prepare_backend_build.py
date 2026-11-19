from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_ROOT.parents[1]
BUILD_SCRIPT = BACKEND_ROOT / "scripts" / "build_backend.py"


def python_version(executable: Path) -> tuple[int, int] | None:
    try:
        result = subprocess.run(
            [str(executable), "-c", "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"],
            check=True,
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    try:
        major, minor = result.stdout.strip().split(".", maxsplit=1)
        return int(major), int(minor)
    except ValueError:
        return None


def choose_build_python() -> Path:
    configured = os.environ.get("KARDO_BACKEND_BUILD_PYTHON")
    candidates = []
    if configured:
        candidates.append(Path(configured).expanduser())
    candidates.append(Path(sys.executable))
    candidates.append(REPO_ROOT / ".tools" / "kardo-backend-build-python312" / "Scripts" / "python.exe")

    seen: set[Path] = set()
    for candidate in candidates:
        try:
            candidate = candidate.resolve(strict=True)
        except OSError:
            continue
        if candidate in seen:
            continue
        seen.add(candidate)
        if python_version(candidate) == (3, 12):
            return candidate
    raise SystemExit(
        "Kardo's frozen backend requires Python 3.12. Set KARDO_BACKEND_BUILD_PYTHON "
        "or install the pinned backend build environment."
    )


def main() -> int:
    interpreter = choose_build_python()
    subprocess.run([str(interpreter), str(BUILD_SCRIPT)], cwd=BACKEND_ROOT, check=True, timeout=900)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
