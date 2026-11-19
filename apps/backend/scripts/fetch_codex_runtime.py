from __future__ import annotations

import hashlib
import json
import os
import shutil
import tarfile
import tempfile
from pathlib import Path, PurePosixPath
from urllib.request import Request, urlopen


VERSION = "0.167.2"
TARGET = "x86_64-pc-windows-msvc"
SHA256 = "52d018f8ff2d87bf39de4448c4a5d68421e1377a6c5b4281e10f67b8c7b91888"
URL = (
    "https://github.com/openai/codex/releases/download/rust-v0.167.2/"
    "codex-app-server-package-x86_64-pc-windows-msvc.tar.gz"
)
BACKEND_ROOT = Path(__file__).resolve().parents[1]
BUILD_ROOT = BACKEND_ROOT / "build"
ARCHIVE = BUILD_ROOT / "codex-runtime-cache" / "codex-app-server-package.tar.gz"
RUNTIME = BUILD_ROOT / "codex-runtime"
ENTRYPOINT = Path("bin/codex-app-server.exe")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def obtain_archive() -> None:
    ARCHIVE.parent.mkdir(parents=True, exist_ok=True)
    supplied = os.environ.get("KARDO_CODEX_PACKAGE_ARCHIVE")
    source = Path(supplied).expanduser() if supplied else None
    if source is not None:
        source = source.resolve(strict=True)
        if sha256(source) != SHA256:
            raise SystemExit("Supplied Codex runtime archive failed SHA-256 verification.")
        if source != ARCHIVE:
            shutil.copyfile(source, ARCHIVE)
    if ARCHIVE.is_file() and sha256(ARCHIVE) == SHA256:
        return

    ARCHIVE.unlink(missing_ok=True)
    temporary = ARCHIVE.with_suffix(".download")
    request = Request(URL, headers={"User-Agent": "Kardo-runtime-builder"})
    try:
        with urlopen(request, timeout=120) as response, temporary.open("wb") as output:
            shutil.copyfileobj(response, output, length=1024 * 1024)
        if sha256(temporary) != SHA256:
            raise SystemExit("Downloaded Codex runtime archive failed SHA-256 verification.")
        temporary.replace(ARCHIVE)
    finally:
        temporary.unlink(missing_ok=True)


def extract_archive() -> Path:
    if RUNTIME.exists():
        manifest_path = RUNTIME / "codex-package.json"
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            raise SystemExit(f"Existing Codex runtime staging directory is invalid: {RUNTIME}")
        if (
            manifest.get("version") != VERSION
            or manifest.get("target") != TARGET
            or manifest.get("variant") != "codex-app-server"
            or not (RUNTIME / ENTRYPOINT).is_file()
        ):
            raise SystemExit(f"Existing Codex runtime staging directory is invalid: {RUNTIME}")
        return RUNTIME

    with tempfile.TemporaryDirectory(prefix="kardo-codex-stage-", dir=BUILD_ROOT) as stage_name:
        stage = Path(stage_name).resolve()
        with tarfile.open(ARCHIVE, mode="r:gz") as archive:
            members = archive.getmembers()
            if len(members) != 10:
                raise SystemExit("Codex runtime archive has an unexpected file count.")
            for member in members:
                relative = PurePosixPath(member.name)
                if (
                    relative.is_absolute()
                    or not relative.parts
                    or ".." in relative.parts
                    or "\\" in member.name
                    or ":" in relative.parts[0]
                ):
                    raise SystemExit("Codex runtime archive contains an unsafe path.")
                if not (member.isdir() or member.isfile()):
                    raise SystemExit("Codex runtime archive contains an unsupported entry type.")
                destination = (stage / Path(*relative.parts)).resolve()
                if not destination.is_relative_to(stage):
                    raise SystemExit("Codex runtime archive path escaped its staging directory.")
                if member.isdir():
                    destination.mkdir(parents=True, exist_ok=True)
                    continue
                source = archive.extractfile(member)
                if source is None:
                    raise SystemExit("Codex runtime archive contains an unreadable file.")
                destination.parent.mkdir(parents=True, exist_ok=True)
                with source, destination.open("wb") as output:
                    shutil.copyfileobj(source, output, length=1024 * 1024)

        manifest_path = stage / "codex-package.json"
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            raise SystemExit("Official Codex package manifest is missing or invalid.")
        if (
            manifest.get("version") != VERSION
            or manifest.get("target") != TARGET
            or manifest.get("variant") != "codex-app-server"
            or manifest.get("entrypoint") != ENTRYPOINT.as_posix()
        ):
            raise SystemExit("Official Codex package metadata does not match the pinned runtime.")
        required = (
            ENTRYPOINT,
            Path("bin/codex-code-mode-host.exe"),
            Path("bin/codex-exec-server.exe"),
            Path("codex-path/rg.exe"),
            Path("codex-resources/codex-command-runner.exe"),
            Path("codex-resources/codex-windows-sandbox-setup.exe"),
        )
        if any(not (stage / path).is_file() or (stage / path).stat().st_size == 0 for path in required):
            raise SystemExit("Official Codex package is missing a required Windows runtime file.")
        stage.rename(RUNTIME)
    return RUNTIME


def main() -> int:
    if os.name != "nt":
        raise SystemExit("The bundled Codex App Server package is Windows x64 only.")
    BUILD_ROOT.mkdir(parents=True, exist_ok=True)
    obtain_archive()
    runtime = extract_archive()
    print(f"runtime={runtime}")
    print(f"version={VERSION}")
    print(f"archive_sha256={SHA256}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
