# Windows unsigned installer build

This is the current development and acceptance path. Code signing is deferred. Do not disable or bypass Windows security controls.

## Build the backend sidecar

Use the pinned Python 3.12 project environment from `apps/backend`:

```powershell
python -m pip install -r requirements.lock -r requirements-build.lock
python scripts/build_backend.py
python scripts/smoke_frozen_backend.py
```

The smoke check starts the frozen backend with a temporary SQLite database, verifies loopback health, sends `shutdown` over stdin, and requires exit code 0. The sidecar is unsigned and does not require Python on the end-user machine.

## Build the desktop installer

Build from `apps/desktop` after the backend sidecar exists:

```powershell
npm ci
npm run tauri -- build --bundles nsis
```

The Tauri configuration embeds `apps/backend/build/frozen-backend/kardo-backend.exe` as a resource. The expected NSIS output is under `src-tauri/target/release/bundle/nsis/`. Check the final artifact's signature and SHA-256; never describe an unsigned package as trusted or signed.

For the plan's stable local artifact name, copy `src-tauri/target/release/bundle/nsis/Kardo_0.1.0_x64-setup.exe` to `../../dist/Kardo-Setup-x64.exe` from `apps/desktop`, then verify the copy hash matches and Authenticode reports `NotSigned`.

Create a build manifest from the repository root with `apps/backend/.venv/Scripts/python.exe scripts/write_unsigned_artifact_manifest.py`. It records the source snapshot digest, Git HEAD/dirty state, lockfile hashes, tool versions, and hashes/signature status for the installer and both executables. A dirty worktree is explicitly recorded; the manifest does not claim that it is a committed release.

## Windows acceptance

Test installation, real GUI launch, backend startup/shutdown, upgrade, and uninstall on Windows 11 x64 with default security settings. The default uninstaller must preserve the user's app data. Record SmartScreen or Smart App Control warnings/blocks as observed; do not suppress them. A locally built file without Mark-of-the-Web does not prove the warning behavior for a browser-downloaded file.

Do not publish local test databases, Codex state, credentials, environment files, or machine-specific logs. Public source publication requires a separate final scrub of the working tree and Git history.
