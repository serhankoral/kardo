from __future__ import annotations

import hashlib
import json
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "dist" / "Kardo-Setup-x64.exe"
ARTIFACTS = {
    "installer": INSTALLER,
    "desktop": ROOT / "apps" / "desktop" / "src-tauri" / "target" / "release" / "kardo-desktop.exe",
    "backend": ROOT / "apps" / "desktop" / "src-tauri" / "target" / "release" / "kardo-backend.exe",
}
SIGNATURE_STATUS = ROOT / "dist" / "authenticode-status.json"
SOURCE_PATHS = (
    "apps/backend",
    "apps/desktop",
    "rust-toolchain.toml",
)
BUILD_RECIPE_PATHS = (
    ".github/workflows/windows-unsigned-build.yml",
    "scripts/write_unsigned_artifact_manifest.py",
    "docs/installation/windows-unsigned-build.md",
)
LOCKFILES = (
    "apps/backend/requirements.lock",
    "apps/backend/requirements-build.lock",
    "apps/backend/pyproject.toml",
    "apps/desktop/package-lock.json",
    "apps/desktop/package.json",
    "apps/desktop/src-tauri/Cargo.lock",
    "apps/desktop/src-tauri/Cargo.toml",
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def source_files() -> list[Path]:
    result = subprocess.run(
        ["git", "ls-files", "--cached", "-z", "--", *SOURCE_PATHS],
        cwd=ROOT,
        check=True,
        capture_output=True,
    )
    return sorted(ROOT / item.decode("utf-8") for item in result.stdout.split(b"\0") if item)


def source_tree_digest(files: list[Path]) -> str:
    digest = hashlib.sha256()
    for path in files:
        relative = path.relative_to(ROOT).as_posix().encode("utf-8")
        blob = subprocess.run(
            ["git", "show", f"HEAD:{relative.decode('utf-8')}"],
            cwd=ROOT,
            check=True,
            capture_output=True,
        ).stdout
        digest.update(relative)
        digest.update(b"\0")
        digest.update(hashlib.sha256(blob).digest())
        digest.update(b"\n")
    return digest.hexdigest()


def git_value(*arguments: str) -> str:
    result = subprocess.run(
        ["git", *arguments], cwd=ROOT, check=True, capture_output=True, text=True
    )
    return result.stdout.strip()


def authenticode_statuses() -> dict[str, str]:
    try:
        statuses = json.loads(SIGNATURE_STATUS.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as error:
        raise SystemExit(f"Cannot read CI Authenticode status record: {error}") from error
    if not isinstance(statuses, dict) or set(statuses) != set(ARTIFACTS):
        raise SystemExit("CI Authenticode status record does not cover the expected artifacts.")
    if any(not isinstance(value, str) for value in statuses.values()):
        raise SystemExit("CI Authenticode status record contains an invalid status value.")
    return statuses


def main() -> int:
    if sys.platform != "win32":
        raise SystemExit("Artifact manifest generation is supported on Windows only.")
    required = (*ARTIFACTS.values(), SIGNATURE_STATUS, *(ROOT / name for name in LOCKFILES))
    missing = [str(path.relative_to(ROOT)) for path in required if not path.is_file()]
    if missing:
        raise SystemExit(f"Required build output/input is missing: {', '.join(missing)}")

    files = source_files()
    if not files:
        raise SystemExit("No source files were found for the build snapshot.")
    signatures = authenticode_statuses()
    unexpected = {name: status for name, status in signatures.items() if status != "NotSigned"}
    if unexpected:
        raise SystemExit(f"This manifest is for unsigned artifacts only; found: {unexpected}")
    status = git_value("status", "--porcelain=v1", "--untracked-files=all")
    head = git_value("rev-parse", "HEAD")
    manifest = {
        "manifest_version": 1,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "platform": f"Windows {platform.machine()}",
        "source": {
            "git_head": head,
            "worktree_dirty": bool(status),
            "worktree_status": status.splitlines(),
            "source_file_count": len(files),
            "source_tree_sha256_basis": "git-blobs-at-HEAD",
            "source_tree_sha256": source_tree_digest(files),
        },
        "build_recipe_sha256": {
            name: sha256(ROOT / name) for name in BUILD_RECIPE_PATHS
        },
        "build_tools": {
            "python": platform.python_version(),
            "rustc": subprocess.run(["rustc", "--version"], cwd=ROOT, check=True, capture_output=True, text=True).stdout.strip(),
            "cargo": subprocess.run(["cargo", "--version"], cwd=ROOT, check=True, capture_output=True, text=True).stdout.strip(),
            "node": subprocess.run(["node", "--version"], cwd=ROOT, check=True, capture_output=True, text=True).stdout.strip(),
            "npm": subprocess.run(["npm.cmd", "--version"], cwd=ROOT, check=True, capture_output=True, text=True).stdout.strip(),
            "pyinstaller": subprocess.run([sys.executable, "-m", "PyInstaller", "--version"], cwd=ROOT / "apps" / "backend", check=True, capture_output=True, text=True).stdout.strip(),
        },
        "lockfiles": {name: sha256(ROOT / name) for name in LOCKFILES},
        "artifacts": {
            name: {
                "path": path.relative_to(ROOT).as_posix(),
                "size_bytes": path.stat().st_size,
                "sha256": sha256(path),
                "authenticode_status": signatures[name],
            }
            for name, path in ARTIFACTS.items()
        },
    }
    manifest_path = ROOT / "dist" / "Kardo-Setup-x64.manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"manifest": manifest_path.relative_to(ROOT).as_posix(), "source_tree_sha256": manifest["source"]["source_tree_sha256"], "installer_sha256": manifest["artifacts"]["installer"]["sha256"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
