# Sprint 17 — Installer and distribution

- **Goal:** Produce verified per-user NSIS online installer and, if legally/reproducibly supported, offline installer.
- **Dependencies:** Sprint 16.
- **Work:** Backend sidecar packaging; signed-source downloads; version/hash/signature validation; rollback; SBOM/licenses/manifests; data-preserving uninstaller.
- **Files:** Installer/build scripts, `dist/**`, install guide, third-party notices, release tests.
- **Tests:** Install/upgrade/repair/uninstall; hash/signature rejection; download resume/failure; rollback; optional component selection; data retention.
- **Acceptance:** Correct named x64 artifacts and release evidence; no developer tool dependency; no fabricated signature.
- **Rollback:** Withdraw generated artifacts and restore prior per-user app version while preserving user data.
