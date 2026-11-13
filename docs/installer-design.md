# Installer design

Target: per-user Windows 11 x64 Tauri 2 NSIS installer, `Kardo-Setup-x64.exe`, plus an offline installer only when redistribution rights and tested packaging support it. Install under `%LOCALAPPDATA%\\Kardo`; create Start Menu and optional desktop shortcuts; do not require administrator rights or developer toolchains.

Bundle a pinned Python backend sidecar and validated application resources. Codex CLI and optional services must be obtained only from verified, version-pinned official sources or redistributable packages. Verify SHA256 and Authenticode where available before execution. Avoid `latest`. Online downloads need resumability and rollback. Offline packages may include only dependencies whose licenses permit redistribution.

Release outputs include hashes, manifest, SBOM, third-party notices, installation guide, and test evidence. No production certificate is assumed. Never fabricate a signature. Uninstaller stops app-managed services and removes program/runtime files while preserving user data by default.
