# Sprint 18 — Clean Windows acceptance and final release

- **Status:** IN_PROGRESS (2026-11-18).

- **Goal:** Test actual clean Windows 11 x64 installation and end-to-end operation, then report release readiness.
- **Dependencies:** Sprint 17.
- **Work:** Online/offline install matrix, first-run setup, user OAuth, real configured provider, task/resume, memory, upgrade, uninstall/data preservation.
- **Files:** Test reports, known limitations, final release manifest and artifacts.
- **Tests:** Full user-provided matrix on clean VM(s), recording evidence and failures without simulation being presented as real execution.
- **Acceptance:** Every required release criterion has evidence; blocked cases are documented and product is not called complete.
- **Rollback:** Stop distribution, retain test evidence, restore prior signed release if available, preserve user data.

## Initial evidence audit - 2026-11-18

Sprint 17 is COMPLETED; its test-only unsigned installer and security evidence are recorded in `tasks/SPRINT-17.md`. Sprint 18 is active, but this initial audit does not claim final release readiness.

| Required area | Status | Current evidence / next action |
|---|---|---|
| Clean Windows 11 x64 installation and first-run UI/backend | PASS (test-only package) | Reuse `docs/evidence/sprint-17/sandbox-clean-20261117/final-clean-lifecycle.txt` and GUI screenshot for that exact candidate; repeat only if the final release candidate changes. |
| Online/offline installer matrix | UNKNOWN | Existing test covers one online-like local install, not a verified offline prerequisite matrix. Define and run supported cases on clean Windows. |
| User OAuth | NOT TESTED | No user-owned OAuth authorization was performed. Exercise only a supported flow with user-controlled credentials. |
| Real configured provider request | NOT TESTED | No live provider inference is evidenced in this final Windows acceptance. Do not use paid service or credentials without explicit user configuration. |
| Task execution and resume in installed app | UNKNOWN | Existing Sprint 16B GUI workflow is PASS in its scope; installed-build task/resume end-to-end needs distinct evidence. |
| Memory persistence in installed app | UNKNOWN | Verify persisted memory across restart using non-sensitive test data. |
| Upgrade and uninstall/data preservation | PASS (historical test package) | Sprint 17 historical 0.1.0→0.1.1 upgrade, rollback, repair and uninstall evidence is recorded; repeat only if candidate/persistence contract changes. |
| Final release candidate, manifest, installer hash and release readiness | NOT READY | No stable release has been created. Rebuild and re-audit only after release-candidate source changes are settled. |

First action is a static audit of current setup, OAuth/provider, task/resume, and memory flows against the installed-package scenario; do not rerun already passing CI, backend shutdown, or identical installer lifecycle checks without a changed candidate or a specific gap.
