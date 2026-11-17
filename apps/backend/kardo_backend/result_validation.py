from __future__ import annotations

import hashlib
import re
import stat
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Mapping

from .security import SecurityError, WorkspaceBoundary


def validate_expected_artifact(value: Mapping[str, object], workspace: Path) -> dict[str, object]:
    """Verify one user-declared file assertion without following workspace symlinks."""
    relative = value.get("path")
    expected = value.get("sha256")
    if not isinstance(relative, str) or not relative or "\x00" in relative or "\\" in relative:
        raise ValueError("expected_artifact_path_invalid")
    if not isinstance(expected, str) or re.fullmatch(r"[0-9a-fA-F]{64}", expected) is None:
        raise ValueError("expected_artifact_sha256_invalid")
    posix, windows = PurePosixPath(relative), PureWindowsPath(relative)
    if not posix.parts or posix.is_absolute() or windows.is_absolute() or windows.drive or any(
        part in {"", ".", ".."} for part in posix.parts
    ):
        raise ValueError("expected_artifact_path_invalid")

    boundary = WorkspaceBoundary(workspace)
    candidate = boundary.root.joinpath(*posix.parts)
    current = boundary.root
    try:
        for part in posix.parts:
            current = current / part
            if current.is_symlink():
                raise ValueError("expected_artifact_symlink_rejected")
        resolved = boundary.resolve(candidate, must_exist=True)
        metadata = resolved.stat(follow_symlinks=False)
    except SecurityError as exc:
        raise ValueError("expected_artifact_path_invalid") from exc
    except OSError as exc:
        raise ValueError("expected_artifact_unavailable") from exc
    if not stat.S_ISREG(metadata.st_mode):
        raise ValueError("expected_artifact_not_regular_file")
    content = resolved.read_bytes()
    actual = hashlib.sha256(content).hexdigest()
    return {
        "status": "passed" if actual.lower() == expected.lower() else "failed",
        "path": posix.as_posix(),
        "bytes": len(content),
        "expected_sha256": expected.lower(),
        "actual_sha256": actual,
    }
