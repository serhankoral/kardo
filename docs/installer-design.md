# Installer design

Target: per-user Windows 11 x64 Tauri 2 NSIS installer, `Kardo-Setup-x64.exe`, plus an offline installer only when redistribution rights and tested packaging support it. Install under `%LOCALAPPDATA%\\Kardo`; create Start Menu and optional desktop shortcuts; do not require administrator rights or developer toolchains. The proposed future update manager keeps each release in `app\\versions\\<SemVer>` and activates versions through a stable per-user launcher record rather than replacing a running executable.

## Planned installation entrypoints

The final direct-distribution plan has two methods:

1. `Kardo-Setup-x64.exe`: interactive NSIS setup with per-user install and configuration.
2. `Install-Kardo.ps1`: a trusted Authenticode-signed PowerShell entrypoint that checks Windows version/architecture, WebView2, disk and package compatibility, verifies the same release payload, then dispatches install/update/uninstall through the shared installation core.

Both consume the exact same signed application payload and release manifest; CI must compare file hashes to prevent the methods from drifting. The PowerShell path must not use `ExecutionPolicy Bypass`, change policy, elevate, or install developer toolchains system-wide. It verifies its own trusted Authenticode signature and the payload publisher/hash before running the shared install core. Both methods install per-user, report their actions, use the same Maintenance & Update Manager, preserve user data, and share rollback behavior.

ADR-0004 records signature and distribution options. `tasks/SPRINT-20-DUAL-INSTALLATION.md` plans implementation and Smart App Control-enabled Windows 11 acceptance. Neither installer method is implemented by this planning change.

## Planned installation entrypoints

The final direct-distribution plan has two methods:

1. `Kardo-Setup-x64.exe`: the interactive NSIS setup.
2. `Install-Kardo.ps1`: a trusted Authenticode-signed PowerShell entrypoint that checks environment/dependencies, verifies the same release payload, and dispatches install/update/uninstall through the shared installation core.

Both consume the exact same signed application payload and release manifest; CI must compare file hashes to prevent the methods from drifting. The PowerShell path must not use `ExecutionPolicy Bypass`, change policy, elevate, or install developer toolchains system-wide. It verifies its own trusted Authenticode signature and the payload publisher/hash before running the shared install core. Both methods install per-user, report their actions, use the same Maintenance & Update Manager, preserve user data, and share rollback behavior.

ADR-0004 records signature and distribution options. `tasks/SPRINT-20-DUAL-INSTALLATION.md` plans implementation and Smart App Control-enabled Windows 11 acceptance. Neither installer method is implemented by this plan.

Bundle a pinned Python backend sidecar and validated application resources. Codex CLI and optional services must be obtained only from verified, version-pinned official sources or redistributable packages. Verify SHA256 and Authenticode where available before execution. Avoid `latest`. Online downloads need resumability and rollback. Offline packages may include only dependencies whose licenses permit redistribution.

Release outputs include hashes, a signed manifest, SBOM, third-party notices, installation guide, and test evidence. No production certificate or manifest-signing key is assumed; their identity and custody are open decisions in ADR-0002, ADR-0003, and ADR-0004. Never fabricate a signature. The future Windows Build Runner will verify the single signed app/sidecar payload and the final `Kardo-Setup-x64.exe`; the PowerShell entrypoint consumes the same signed payload. Tauri's current `bundle.active=false` remains unchanged until the release sprint is authorized. Uninstaller stops app-managed services and removes program/runtime files while preserving user data by default. Update transaction, backup, migration, health-check, and rollback requirements are defined for future Sprint 19 in `docs/maintenance-update-manager.md`.
