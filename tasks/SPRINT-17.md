# Sprint 17 - Installer and distribution

- **Status:** COMPLETED (2026-11-18).
- **Goal:** Produce and validate the ordinary per-user Windows installer without code signing, then make an evidence-based distribution decision.
- **Dependencies:** Sprint 16 and Sprint 16A (both remain COMPLETED).
- **Signing decision:** Signing is explicitly deferred. Test-only packages are unsigned and must not be described as trusted/signed. Do not disable or bypass Windows security.
- **Rollback:** Withdraw generated artifacts and restore the prior app version while preserving user data.

## Current verification - 2026-11-17

### Implementation and targeted checks

- Release builds hash the frozen `kardo-backend.exe`, embed the expected SHA-256, and reject a packaged sidecar whose bytes differ. A missing release sidecar fails the build.
- Backend startup errors are written to `%APPDATA%\app.kardo.desktop\backend-startup-error.txt` without credentials. Managed shutdown now appends one compact JSONL record to `%APPDATA%\app.kardo.desktop\backend-lifecycle.jsonl` containing backend PID, whether stdin shutdown was sent, forced termination status, and the actual `Child::wait()` exit code.
- `cargo test --manifest-path apps/desktop/src-tauri/Cargo.toml --locked --lib backend_lifecycle_record_preserves_exit_and_shutdown_facts`: **PASS** (1 passed). The serialization test asserts one JSON line and preserves the shutdown facts.
- Existing targeted sidecar hash/tamper tests, release embedded-hash test, and release check are retained as PASS in the preceding verification record; they were not unnecessarily repeated.
- `cargo fmt --check --manifest-path apps/desktop/src-tauri/Cargo.toml`: **PASS** after formatting only the required Rust sources (`src/lib.rs`, `build.rs`). No behavior changes were made. `build.rs` targeted rustfmt check: **PASS**.
- SBOM generation after the generator changes: **PASS**. Reproducibility check ran the generator twice and all CycloneDX/notice SHA-256 values remained identical. Outputs: npm 132 components; Rust/Cargo 255; Python runtime lock 17; Python build lock 7; frozen runtime 2. No unknown license metadata in these inventories. The Python requirements BOM is explicitly a flat lock inventory. Runtime BOM records CPython 3.12.14 and PyInstaller bootloader 6.22.3; the CPython license title comes from the selected build interpreter's `LICENSE.txt`, and PyInstaller's bootloader exception is referenced from its upstream `COPYING.txt`. WebView2 is an external Windows runtime. Exact extracted Python DLL byte identity inside the one-file sidecar is not asserted; full license texts are not bundled by the generated inventory.
- Evidence: `docs/sbom/`, `scripts/generate_sbom.py`, and final pinned-toolchain result `docs/evidence/sprint-17/cargo-fmt-check-final.txt` (the earlier failed attempt remains preserved in `cargo-fmt-check.txt`).

### Latest clean-profile package run

- Test-only package: `docs/evidence/sprint-17/sandbox-clean-20261117/Kardo-test-0.1.1-jsonl.exe`, version `0.1.1`, unsigned (`NotSigned`), 19,238,742 bytes, SHA-256 `F844CCF38C2325BF081D7233DF3B764997736A4D9DA674FA03A8F8554E184E42`.
- Source identity: HEAD `c273ed9cb07ea0fb52e17f511ce3f3c87f59f742`, dirty worktree; tracked `apps/backend` + `apps/desktop` tree fingerprint `0dde50a007954eecae6148d46615b3a1555a825b7d1323f2014bb5cfb2a04c3b` (92 files). This is a local test build, not a hosted release artifact. Manifest: `docs/evidence/sprint-17/sandbox-clean-20261117/final-installer-manifest.json`.
- A stale Sandbox session was detected by the clean-baseline guard and the test aborted before changes. That first attempt is retained in `final-clean-lifecycle.txt`. A new Sandbox instance `3c9f2f22-5b49-4f32-957f-4ec35f7bb731` was then started. Guest identity was `WDAGUtilityAccount`, Windows 11 Enterprise build 26100; baseline had no Kardo install directory, app data, uninstall registration, or Kardo process.
- The candidate installer ran without developer tools and exited 0, `forced=false`. The installed GUI and packaged backend started. Process chain: desktop PID 7980, parent 7732; backend supervisor PID 7280, parent 7980; worker PID 5172, parent 7280. First-run SQLite data was created. Screenshot: `docs/evidence/sprint-17/sandbox-clean-20261117/final-clean-first-run-gui.png` (SHA-256 `D752B4978676706C693C61B1DC11A7FBC101E06FC624F77B72D9D5DED89AF3EB`).
- Normal `CloseMainWindow` was accepted; no KARDO processes remained and `forced=false`. Application-managed JSONL recorded backend PID 7280, `shutdown_stdin_sent=true`, `exit_code=0`, `forced=false`. Thus exit-code evidence is from the process-owning `Child::wait()`, not an external observer's null `Process.ExitCode`. Full log: `docs/evidence/sprint-17/sandbox-clean-20261117/final-clean-lifecycle.txt`.
- Current-package browser/MOTW/security result is recorded below from a real Edge HTTPS download inside Windows Sandbox.
- The exact candidate was made available as a private, 3-day GitHub Actions artifact by temporary branch `codex/sprint17-private-edge-test` and commit `757aacaaf9741c93d4bee3c6265bebcb585ec892`. The branch contains only the exact installer, its source/hash manifest, and a hash-check/upload workflow; no `main` changes or release were made. Workflow run `44171085929` passed and uploaded artifact `kardo-sprint17-test-installer-c273ed9`. A host-side Actions download independently matched the original candidate size and SHA-256; this is not counted as the required Edge download.
- Sandbox Edge was opened to the private Actions run. It displayed GitHub's signed-out 404 page. A screenshot is `docs/evidence/sprint-17/sandbox-clean-20261117/sandbox-edge-artifact.png`; user sign-in is required before the private artifact can be downloaded in that guest. No credential was entered or recorded.
- A PowerShell automation attempt against the earlier Sandbox profile returned a clean-baseline failure (the profile still had test state); the profile was stopped and a fresh one created. The initial CUA capture was unavailable; `wsb exec` against the new instance produced the actual successful guest run above. No authentication or elevation was used.

### Preserved historical findings

- Earlier test-only 0.1.0 to 0.1.1 upgrade preserved the SQLite hash and marker; rollback restored the prior version and preserved both; repair restored an isolated sidecar with its expected digest; uninstall removed app binaries while retaining user data. Their logs remain under `docs/evidence/sprint-17/sandbox-existing-20261117/` and `sandbox-clean-20261117/`. Earlier sidecar-tamper unit/release checks passed.
- An external process-handle observer returned null exit-code fields despite natural close; this remains an unsuccessful diagnostic attempt and is superseded for managed exit-code proof by the latest application-owned record.
- An earlier JSONL implementation formatted a record across multiple lines; its parser failed. It was corrected to use `serde_json::to_string`, the targeted unit test passed, and the latest Sandbox run recorded one valid line with exit code 0. The earlier failure remains visible in `lifecycle-package-run.txt`.
- A direct stdin-shutdown experiment raced Uvicorn startup and failed; it is not treated as a product lifecycle pass or failure.

## Acceptance matrix

| Criterion | Status | Evidence / remaining gap |
|---|---|---|
| Unsigned per-user installer installs on Windows 11 x64 without developer tools | PASS (test build) | Latest candidate installed in Windows 11 Enterprise Sandbox; installer exit 0, files and GUI present. Not a release artifact. |
| Truly clean profile, first launch, and data directory creation | PASS (test build) | New Sandbox baseline and first-run DB in `final-clean-lifecycle.txt`; screenshot `final-clean-first-run-gui.png`. |
| Upgrade preserves data | PASS (historical test build) | SQLite hash and marker unchanged during 0.1.0 to 0.1.1 test upgrade. |
| Repair restores app files and preserves data | PASS (historical test build) | `repair-test.txt`; sidecar SHA matched and DB/marker retained. |
| Rollback restores prior version and preserves data | PASS (historical test build) | `rollback-test.txt`; prior DisplayVersion, DB hash and marker verified. |
| Uninstall removes app files and retains user data | PASS (historical test build) | `direct-uninstall.txt`; data retained. Earlier uninstall process exit code was not recorded. |
| Sidecar integrity and tamper rejection | PASS | Targeted tests plus installed sidecar SHA match. |
| Actual GUI and packaged backend start | PASS | Current clean-profile run; PID parent chain and actual GUI screenshot recorded. |
| Natural shutdown, stdin shutdown, backend exit code 0, and no remaining processes | PASS | Current run: managed JSONL `shutdown_stdin_sent=true`, `exit_code=0`, `forced=false`; process count 0 after accepted normal close. |
| Latest test package's Edge HTTPS download, Zone.Identifier, SmartScreen/SAC behavior | PASS (observed test) | `edge-download-integrity.txt`: actual Edge HTTPS download, ZIP and extracted EXE ZoneId=3; EXE size/hash match source candidate. SAC registry state=Evaluation (`VerifiedAndReputablePolicyState=2`), not Enforcement. Normal shell launch displayed the generic unsigned-publisher Open File Security Warning; no SmartScreen-branded interstitial or block was observed. The warning was closed without clicking Run. SmartScreen-specific reputation outcome and SAC Enforcement behavior remain UNKNOWN and are not claimed. |
| Reproducible SBOM and third-party license inventory | PASS (inventory); UNKNOWN (full-text notice completeness) | Five CycloneDX inventories, 413 total component records, zero missing license metadata; package-to-license groups in `THIRD_PARTY_NOTICES.md`. Full license text bundle/legal review is not established. |
| Pinned-toolchain `cargo fmt --check` | PASS | Formatted only `src/lib.rs` and `build.rs`; full check and targeted `build.rs` check now pass. |

## Sprint decision

Sprint 17 is **COMPLETED** (2026-11-18). All mandatory installation, update/rollback, integrity, lifecycle, SBOM inventory, formatting, and latest-package HTTPS/MOTW/default-security observation rows have evidence. The security observation is limited to the actual environment: Windows 11 Enterprise Sandbox, SAC Evaluation, and a generic unsigned-publisher shell warning that was canceled without bypass; SmartScreen Enforcement and SmartScreen-specific reputation UI were not tested. Full-text license notice/legal review remains outside this sprint's mandatory inventory criterion and is not asserted. No security-policy change or modification to `dist/Kardo-Setup-x64.exe` was made; its SHA-256 remains `FA56C1541A106EFC868889C81D62C1A62064D9BA6FAD232F3CC850400D556A57`. The authorized temporary artifact branch commit is `757aaca`; the main-branch batch commit/push is pending the final staged audit.

### Edge download and default security evidence - 2026-11-18

- Private Actions run `44171085929`, artifact `14368296216`, was opened in the authenticated Windows Sandbox Edge session. Evidence screenshot: `sandbox-clean-20261117/edge-download-complete.png`.
- ZIP: 19,238,908 bytes, SHA-256 `B03012D09D1ADD7D02E613306A22947FD75E5C1269CCAE8A5BF96FFABE59B6BA`, `ZoneId=3`.
- Extracted test installer: 19,238,742 bytes, SHA-256 `F844CCF38C2325BF081D7233DF3B764997736A4D9DA674FA03A8F8554E184E42`, `ZoneId=3`; this equals the previously tested candidate. Signed artifact URL was redacted from the evidence log; the guest's MOTW stream was left intact.
- SAC `VerifiedAndReputablePolicyState=2` (Evaluation). SmartScreen policy registry values were not configured; the SmartScreen Debug event channel was disabled and had no records. During normal launch a Windows Shell “Open File - Security Warning” dialog displayed “Publisher could not be verified” / “Unknown Publisher”. A `smartscreen.exe` process was observed, but no SmartScreen-branded warning or reputation verdict was visible. The dialog was closed with its cancel/close path; Run was not clicked and installer execution was not confirmed.
- Evidence: `edge-download-integrity.txt`, `security-state-sprint17.txt`, `smartscreen-event-check.txt`, `installer-security-dialog-window.png`, `installer-security-dialog.txt`, `installer-security-launch.txt`, `installer-process-observer.txt`.
