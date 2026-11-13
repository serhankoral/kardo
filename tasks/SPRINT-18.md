# Sprint 18 — Clean Windows acceptance and final release

- **Goal:** Test actual clean Windows 11 x64 installation and end-to-end operation, then report release readiness.
- **Dependencies:** Sprint 17.
- **Work:** Online/offline install matrix, first-run setup, user OAuth, real configured provider, task/resume, memory, upgrade, uninstall/data preservation.
- **Files:** Test reports, known limitations, final release manifest and artifacts.
- **Tests:** Full user-provided matrix on clean VM(s), recording evidence and failures without simulation being presented as real execution.
- **Acceptance:** Every required release criterion has evidence; blocked cases are documented and product is not called complete.
- **Rollback:** Stop distribution, retain test evidence, restore prior signed release if available, preserve user data.
