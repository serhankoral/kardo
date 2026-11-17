# Sprint 17 - Installer and distribution

- **Status:** BLOCKED pending Sprint 16A Windows build-lane acceptance.
- **Goal:** Produce and validate the ordinary per-user Windows installer without code signing, then make an evidence-based distribution decision.
- **Dependencies:** Sprint 16 and Sprint 16A.
- **Work:** Package the backend sidecar; validate dependency and WebView2 handling; create the Tauri NSIS installer; preserve user data on upgrade/uninstall; verify version and hash; document rollback, SBOM, and licenses.
- **Signing decision:** Signing is explicitly deferred. The first release-candidate installer is unsigned and must be labeled as such. Test on Windows with default security settings; if SmartScreen/Smart App Control or another policy blocks it, record the exact result and revisit trusted signing then. Do not disable or bypass Windows security. Microsoft Store MSIX is an optional future route, not a current requirement.
- **Files:** Installer/build scripts, `dist/**`, install guide, third-party notices, release tests.
- **Tests:** Clean Windows install/upgrade/repair/uninstall; app launch and backend startup/shutdown; hash rejection; sidecar integrity; rollback; user-data retention; default security warning/block behavior.
- **Acceptance:** The actual installer works on Windows 11 x64 without developer tools; its unsigned status and hash are recorded; installation, upgrade, rollback, and data-retention evidence is complete. Do not claim a trusted publisher signature.
- **Rollback:** Withdraw generated artifacts and restore the prior app version while preserving user data.
