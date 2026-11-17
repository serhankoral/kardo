# Sprint 16A - Windows build runner and reproducible artifacts

- **Status:** COMPLETED (2026-11-17; authenticated Edge download, hash/MOTW verification, and default Windows security behavior observed in Windows Sandbox; see the latest evidence section below).
- **Goal:** Establish a reproducible Windows build lane. Do not acquire, request, or apply a signing certificate as part of this sprint.
- **Dependencies:** Sprint 16 complete. Public source publication remains authorized only after API keys, credentials, user data, and local operational records are scrubbed.
- **Work:** Pin a hosted Windows runner and toolchain; build/test from an audited source revision; produce the ordinary Tauri Windows installer when application and backend sidecar packaging are ready; record artifact hash and unsigned status. Keep validation jobs isolated from any future signing/release workflow.
- **Signing decision:** Explicitly deferred by user. First test the unsigned installer on Windows with default security settings. Do not disable SmartScreen, Smart App Control, Defender, or organizational policy. If Windows blocks the installer or app, stop and report the exact behavior before revisiting signing options. Microsoft Store MSIX signing remains an optional future route, not current sprint work.
- **Files:** CI workflow, pinned runner/toolchain setup, artifact verification, build documentation, test evidence.
- **Tests:** Clean Windows build; Python/frontend/Rust checks; Tauri bundle; hash verification; fresh Windows 11 install/launch/backend lifecycle/uninstall and user-data retention using default security settings. Record SmartScreen and Smart App Control outcomes separately.
- **Acceptance:** Reproducible Windows artifact bound to an exact source revision and lockfiles; installer and app behavior tested on Windows; artifact hash and unsigned status recorded; no developer path or credentials embedded. No claim of trusted publisher identity.
- **Rollback:** Withdraw unverified artifacts and restore the prior app version while preserving user data. Do not change endpoint policy or present an unsigned artifact as signed.

## Current acceptance evidence - 2026-11-17

| Criterion | Status | Evidence |
|---|---|---|
| Pinned Windows build workflow and locked inputs | PASS | `.github/workflows/windows-unsigned-build.yml`; Hosted run 44117365174 completed successfully on commit `ceb9da5`. |
| Frozen backend builds and starts without user Python | PASS | PyInstaller 6.22.3 one-file backend; smoke verified loopback health, temporary DB initialization, stdin `shutdown`, natural exit 0. SHA-256 `1e05741bd2fbd67042302ad271369155b70b43d15bc01e24976f7c588db5316f`. |
| Desktop checks and NSIS packaging | PASS hosted | Run 44117365174 passed `cargo check --locked` and unsigned NSIS build. |
| Unsigned installer artifact and integrity record | PASS hosted | Run 44117365174 artifact installer: 19,771,386 bytes, SHA-256 `a3f7898703dc68111c715f65ef888699415882dcc732a41ee48fee49a4c31753`, Authenticode `NotSigned`; downloaded artifact matched manifest. |
| Fresh install, GUI/backend launch and clean natural exit | PASS for the prior local acceptance; Sandbox guest launch/close observed (guest exit-code capture UNKNOWN) | Prior local test: silent installer returned 0; real Kardo window and loopback backend appeared; `CloseMainWindow` accepted; app and both observed PyInstaller processes exited naturally with code 0, no descendant remained, `forced=false`. Current Sandbox run also launched the Kardo window/backend and closed naturally with no remaining Kardo/backend process; see `installer-launch.txt` and `post-install-cleanup.txt`. App-specific data created by the prior local run was preserved. |
| Uninstall and user data retention | PASS locally | Owned uninstaller returned 0; installation directory was removed; app database remained. Preserve `%APPDATA%\app.kardo.desktop`; do not remove test-created app data. |
| SmartScreen / Smart App Control on a browser-downloaded file | PASS (observed in this guest) | Authenticated Edge downloaded the run artifact; ZIP and shell-extracted EXE both carried `ZoneId=3`. The unsigned EXE was opened through Windows Shell. No SmartScreen, SAC, or UAC warning/block appeared; NSIS installation proceeded and launched Kardo/backend. SAC registry state was `2` (Evaluation, not Enforcement). SmartScreen policy was not explicitly set; its documented default is enabled. Evidence: `docs/evidence/sprint-16a/sandbox-wsb-cli-20261117/`. |
| Exact source-to-hosted-artifact reproducibility | PASS | Run 44117365174 manifest HEAD and Git-blob source digest match its workflow commit and local calculation; downloaded EXE hash/size match manifest. |

**Sprint 16A is COMPLETED. Sprint 17 is IN_PROGRESS.** The browser-authenticated artifact test is now complete. The observed result is specific to this Windows Sandbox guest; SAC was in Evaluation rather than Enforcement, and this test does not claim SAC enforcement behavior or guarantee identical prompts on every Windows device. No signing/certification work was performed.

## Authenticated Sandbox download and security observation - 2026-11-17

- Used the supported Windows Sandbox CLI (`wsb list`, `wsb share`, `wsb exec`) because the computer-use capture did not expose the guest desktop. The guest identity was `WDAGUtilityAccount`; guest OS was Windows 11 Enterprise build 26100. A single empty Sprint 16A evidence folder was shared for output. No host project root or user profile was shared with the guest.
- Edge was already authenticated to `serhankoral/kardo`. The GitHub Actions run 44117365174 artifact was downloaded through the run's browser artifact link. The ZIP was 19,759,642 bytes, SHA-256 `4C35B3208F6D4C64F09E901EAE8F63731E06EFC9FEAD75271616C7B68330B002`; its `Zone.Identifier` reported `ZoneId=3`.
- Extracted using the Windows Shell ZIP namespace. `Kardo-Setup-x64.exe` was 19,771,386 bytes and SHA-256 `A3F7898703DC68111C715F65EF888699415882DCC732A41EE48FEE49A4C31753`, matching the run manifest. EXE `Zone.Identifier` also reported `ZoneId=3`. Authenticode status: `NotSigned`.
- Smart App Control: `VerifiedAndReputablePolicyState=2`, which is Evaluation mode. Enforcement behavior was not tested. SmartScreen policy values were not explicitly set; Microsoft documents the default shell SmartScreen policy as enabled. Windows Security's interactive status page was unavailable in this guest, so the exact UI toggle was not independently read. During Edge download and the normal Shell open of the EXE, no SmartScreen/SAC/UAC warning or block appeared. The installer proceeded, launched the Kardo window and backend, and was then closed naturally; no forced termination was used. The app process exited naturally and no Kardo/backend process remained; the exit-code field was not retrievable in this cleanup probe.
- No security policy, browser security setting, or installer file was changed/unblocked. No “Run anyway” option was used. A direct REST artifact URL returned 401; it was not treated as evidence. The browser run artifact link succeeded.
- Evidence: `guest-download-complete.png` SHA-256 `81665AE00216EE44B5FC36D1DF6C2AF223C7782B9C98675E9111DAB45558DD80`; `guest-installer-launch.png` SHA-256 `56E31DCCC76DF7F5E10034D8FBB06BF71F35B061687443EE0B211F821399A421`; `guest-installer-after-10s.png` SHA-256 `D9A677E62D547F0E65C8336CE568B72450D73537820EF4EAB005069BC71A1476`. Supporting logs: `artifact-integrity.txt` (SHA-256 `2F6E9D3837C9CD69A51A6B60015473F252DCD967F6C43FB8C5431CDAA4A9FEEC`), `security-state.txt` (SHA-256 `5A48A414CA2B4EF1011604C62676A9B41F695AA52AC644F9EA9742861CDC3FD5`), `installer-launch.txt`, `post-install-processes.txt`, and `post-install-cleanup.txt`. All are under `docs/evidence/sprint-16a/sandbox-wsb-cli-20261117/`. Signed blob URL data in the captured metadata was redacted from the host-side evidence log.
- Previously successful Hosted CI, backend, installer build, and local install/uninstall tests were not repeated. Sprint 16B remains COMPLETED. Sprint 17 is now eligible and IN_PROGRESS; see `tasks/SPRINT-17.md`.

## Targeted workflow verification update - 2026-11-17

- CI artifact staging now compares the SHA-256 of the Tauri NSIS output with `dist/Kardo-Setup-x64.exe` before upload. The same comparison was executed against the existing local artifacts: PASS; both hashes are `FA56C1541A106EFC868889C81D62C1A62064D9BA6FAD232F3CC850400D556A57`. The existing manifest's installer hash and `NotSigned` record also matched. Manifest was regenerated after the workflow recipe changed; installer bytes were not rebuilt.
- Workflow/YAML was reviewed manually. `actionlint`, `yamllint`, and a YAML parser are not available locally; no validation tool was installed. YAML parser validation is UNKNOWN, not PASS.
- `git remote -v` is empty, and the final-batch commit policy is active. Hosted Actions cannot be triggered from this dirty tree without committing/pushing; CI remains UNKNOWN. No commit/push was made.
- SmartScreen/Smart App Control was not exercised on the developer machine. Safe test method: use a disposable Windows 11 VM snapshot with default policies, download the actual installer through a browser from its HTTPS artifact source, observe warnings/blocks, and cancel at any warning/block. Do not click a bypass option or change policy. Such a CI artifact is not yet available.
- An unrelated environment hook error was traced to Codex's global `notify`/`legacy_notify` integration and recorded in `docs/progress.md`; no project Git hook, Token Optimizer hook, or Impeccable failure was evidenced. Per repository guardrails, global hook configuration was not edited.

## Evidence collected - 2026-11-17 (partial; sprint remains open)

- Pinned PyInstaller `6.22.3` and build dependencies in `apps/backend/requirements-build.lock`. The one-file backend artifact was 16,798,302 bytes, SHA-256 `1e05741bd2fbd67042302ad271369155b70b43d15bc01e24976f7c588db5316f`, unsigned.
- `apps/backend/scripts/smoke_frozen_backend.py`: startup, loopback health, temporary database initialization, stdin shutdown, and natural exit code 0 all PASS.
- `cargo check --locked`: PASS. `npm run tauri -- build --bundles nsis`: PASS; frontend build passed and emitted the NSIS setup, 19,224,611 bytes, SHA-256 `FA56C1541A106EFC868889C81D62C1A62064D9BA6FAD232F3CC850400D556A57`, Authenticode `NotSigned`.
- Silent install from local disk exited 0. The installed backend hash matched the packaged backend. A real main window and backend process tree appeared. Tauri resolved Windows known-folder paths rather than the supplied APPDATA environment override; it created persistent user data under `%APPDATA%\app.kardo.desktop`. This data was preserved and must not be deleted.
- The app was closed with `CloseMainWindow`; the observed process tree was absent afterward, but process exit codes were not captured: UNKNOWN. The isolated-data assertion failed; SmartScreen/Smart App Control behavior is UNKNOWN because the local artifact had no Mark-of-the-Web and installation was silent.
- The owned test uninstaller exited 0. Its temporary install directory was removed after cleanup delay, and the app database remained. No app processes remained.
- The first build-script invocation used an incorrect relative Python path and failed; the corrected invocation passed. No Windows security setting, certificate, or Store account was changed. No commit or push was made.
- Added `.github/workflows/windows-unsigned-build.yml` with a pinned `windows-2025` runner, pinned GitHub Action commit refs, read-only repository permissions, full backend/frontend/Rust build checks, unsigned-status/hash recording, and a short-retention build artifact. It has not run because the source has not been committed/pushed; CI result is UNKNOWN.
- Remaining before 16A acceptance: reproducible runner/CI proof, a genuinely clean profile, captured GUI/backend natural exit codes, and a non-silent downloaded-file security-warning test. Do not repeat the previous test without changing the isolation method.

### Exit-code evidence correction - 2026-11-17

- A subsequent run captured Windows process handles before exit. The installed GUI window appeared with a loopback backend listener. `CloseMainWindow` was accepted; the app exited naturally with code 0; the PyInstaller backend parent and worker both exited naturally with code 0; no descendant remained; no force was used.
- It reused the fresh Kardo app-data folder created by the earlier isolation failure, so it is not a clean isolated profile. The test install was uninstalled with exit code 0; its install directory was removed and app data remained.
- Remote CI has not run; browser-download SmartScreen/Smart App Control behavior remains UNKNOWN. The GUI process tree evidence closes the previously missing exit codes for this local test only.
- One temporary test-only cache directory remains after the environment rejected recursive cleanup; it was preserved. Do not delete the Kardo AppData database or Codex home created by this test.

## Targeted completion update - 2026-11-17

- Workflow static validation: **PASS** with official `actionlint` v1.7.12 for Windows AMD64. Binary checksum matched the official release checksum and GitHub artifact attestation verification succeeded. `actionlint .github/workflows/windows-unsigned-build.yml` exited 0. No hosted workflow was started.
- Hash guard: **PASS**. Targeted PowerShell check returned 0 for matching source/staged hashes and 1 for mismatched hashes. Existing local installer and manifest hashes still match; installer was not rebuilt.
- Hook: Codex passes `notify` JSON as a single process argument; documented notify configuration provides no file/stdin/IPC transport. Large JSON can fail process creation before any wrapper executes. As authorized for this task, only `notify` was removed from `C:\Users\Serhan\.codex\config.toml`. Backup: `C:\Users\Serhan\.codex\_backups\config.toml.pre-legacy-notify-disable-20261117T133842Z.bak`, SHA-256 `e6b91a11423b169b163a4dfe046c92edee51a94b4477917e95cc6352f08605a1`. TOML parse passed; all other config values remained equal and `hooks.json` hash was unchanged. `codex --version` passed. No after_agent lifecycle retest was performed; computer-use turn-ended notification from this legacy setting is now absent pending a supported host-side fix.
- Hosted CI: **BLOCKED**. GitHub CLI authentication is active; `serhankoral/kardo` exists and is Private but has no default branch. Local Git has no remote and commits/pushes remain deferred to final batch. No hosted run or hosted artifact equivalence is claimed.
- SmartScreen/AppControl: **UNKNOWN**. Smart App Control reported Off. Code Integrity enforcement status `2` means Enforced; user-mode enforcement status `0` means Off. Hyper-V VM inventory returned access denied, and `Win32_DeviceGuard` was unavailable in `root\cimv2`; no disposable VM/snapshot was verified and no browser/Mark-of-the-Web test was run. No security control changed.
- Installer unchanged: `dist/Kardo-Setup-x64.exe`, 19,224,611 bytes, SHA-256 `FA56C1541A106EFC868889C81D62C1A62064D9BA6FAD232F3CC850400D556A57`, Authenticode `NotSigned`.
- Gate: Sprint 16A **IN_PROGRESS**; Sprint 16B **IN_PROGRESS per latest user direction** (previous evidence retained for re-audit); Sprint 17 **BLOCKED**. No commit/push or installer/runtime retest.
## Repository deletion and fresh-session hook check - 2026-11-17

- GitHub: `gh repo view serhankoral/kardo` returned GraphQL “Could not resolve to a Repository”; authenticated account remains `serhankoral`. Local HEAD `449c2775e5e1be4d6780654ab638db169ec1d646`; no remote; 95 worktree entries. No reset, history edit, commit, push, or repository recreation.
- CI dependency: hosted Actions requires a pushed workflow revision. An empty private repo alone cannot run this workflow. Since final-batch commit/push remains required, hosted CI and exact source-to-hosted-artifact reproduction are **BLOCKED**. Defer repository recreation until final delivery; do not count local actionlint/hash checks as hosted CI.
- New CLI session: direct invocation of the installed `codex.ps1 exec --ephemeral --sandbox read-only --json` with a no-tool prompt returned `READY`, exit code 0, in 8.1 seconds. The global config had no `notify` key. No hook failure appeared in the command output. This validates a fresh CLI process with the safe workaround; it does not prove the existing app/CLI process has reloaded config.
- Existing process: local log entry at 2026-11-17 13:47:55 UTC records `codex_core::hook_runtime`, `after_agent`, `legacy_notify`, WinError 206, process `pid:4008`, after config change at 13:38:42 UTC. The process creation timestamp predates the change. This is consistent with stale in-memory configuration in a long-lived process. It was not terminated; restart should occur naturally when the user next starts a new Codex app/CLI process.
- Keep other hooks: `hooks.json` SHA-256 remains `9E9FA9C6EC89C727624C2613A7591F4F69FBD5131E1064A027EF8ED1111A4DED`; no other global hook/config key was edited in this verification.
- SmartScreen/MOTW remains UNKNOWN; no isolated VM/snapshot was available. Sprint 16A IN_PROGRESS; Sprint 17 BLOCKED.
## Authorized Hosted CI bootstrap - 2026-11-17

- User approved early Private repo creation, safe initial commit/push, and necessary CI correction commits. Repo `serhankoral/kardo` is now **Private** and `origin` is set; no source push yet. Local branch `main` starts from the existing HEAD, preserving previous work branch and history.
- No stable release or unsigned-installer Release is being created as part of this bootstrap.
- Gitleaks history/worktree audit found only test-fixture false positives. A newly added key-shaped mock output was changed to an explicit placeholder; staged-diff secret scan is zero-findings. Build outputs, `.tools`, `dist`, credentials, DBs and logs are ignored.
- Root README updated to current pre-release status. Targeted suites following the fixture edits: `test_ai_orchestrator.py` 14/14 PASS and `test_codex_adapter.py` 6/6 PASS.
- Hosted CI is pending the first source push. After push, record workflow URL, result, artifact manifest/source identity, size and SHA-256. SmartScreen/MOTW remains UNKNOWN until tested in a safe isolated Windows 11 VM. Sprint 16A IN_PROGRESS; Sprint 17 BLOCKED.
## Hosted CI first run - 2026-11-17

- Run 44107414091 (`https://github.com/serhankoral/kardo/actions/runs/44107414091`) failed at `actions/setup-python`: requested `3.12.14` was absent from the Windows 2025 runner's published Python manifest; no backend test/build/package step ran.
- The official `actions/python-versions` manifest lists stable Windows x64 Python 3.12.10 and no 3.12.14. Workflow was corrected to exact pinned `3.12.10`. A follow-up push is required before rerunning the hosted workflow. Do not count the failed run as CI acceptance.
## Hosted CI run 2 failure and Windows path assertion fix - 2026-11-17

- Run 44107926309 passed checkout, Node 26.13.1, Python 3.12.10, and backend dependency installation; backend suite ran 120 tests and failed exactly 2 `WorkspaceBoundaryTests` assertions. Remaining steps were skipped.
- Root cause: `WorkspaceBoundary.__post_init__` canonicalizes its root with `Path.resolve(strict=True)`; Windows hosted runner returns `C:\Users\runneradmin\...`, while the original tempfile path used the short alias `C:\Users\RUNNER~1\...`. Security containment passed; only test expectations compared canonical output to the noncanonical input path.
- Updated the two test expectations to use `boundary.root`, the canonical root under test. No production code changed. Local `test_security.py`: **11/11 PASS**. The corrected hosted suite still requires a new CI run.
## Hosted CI run 3 update - 2026-11-17

- Run 44108834610 on `main` (`915b7e8bf4ba74e471abb98e9a9c75d500094dc8`) passed checkout/tool setup, all 120 backend tests, frozen backend smoke, frontend build, Rust check, NSIS installer creation, and the installer hash/AuthentiCode `NotSigned` check.
- Manifest generation failed when Python's `powershell.exe` status query returned exit 1; the artifact upload was skipped. The exact child-process diagnostic is not known because stderr was captured but not surfaced.
- Focused correction moves Authenticode collection into the workflow's existing `pwsh` step and passes a strict JSON status record for installer/desktop/backend to the manifest script. Every status is still required to equal `NotSigned`; missing/extra fields fail closed. Local run against existing binaries generated a manifest and verified all three statuses as `NotSigned`; no installer rebuild.
- Hosted acceptance remains **FAIL for run 3** pending the next run and downloaded artifact/manifest source+hash verification. The installer from run 3 was not uploaded.
- SmartScreen/MOTW remains **UNKNOWN**: no isolated Windows 11 VM/browser download was available. No policy change or bypass.
- Sprint 16A stays **IN_PROGRESS**; Sprint 17 stays **BLOCKED**.

## Run 44112905907 and source mapping caveat - 2026-11-17

- Workflow run `44112905907` succeeded on `18a41c51f5b2146da0d3586a354eb8c897936edb`; all 120 backend tests, frozen backend smoke, frontend, Rust, NSIS, signature/hash, manifest and artifact upload steps passed.
- Downloaded artifact matched its manifest exactly: installer 19,768,582 bytes, SHA-256 `0e2fef3cfd0a2d87f6be7c3d5765d3667ebc31a070bdb9eda8bcc363c141a04e`, `NotSigned`. Manifest HEAD matched the run and `main`.
- Manifest had `worktree_dirty=true`, and its raw workspace source-tree digest differed from the clean local checkout. Therefore clean source-to-build mapping is **UNKNOWN** even though CI/artifact/hash verification passed.
- Follow-up now hashes tracked Git blobs at `HEAD` and records dirty worktree paths so the next run can establish source commit identity and diagnose build mutations. Local manifest check passed; new Hosted CI required.
- Sprint 16A remains IN_PROGRESS pending this integrity follow-up and a safe isolated Win11 MOTW test. Sprint 16B remains IN_PROGRESS; no 16B acceptance evidence was changed. Sprint 17 BLOCKED.

## Hosted CI run 5 verified artifact - 2026-11-17

- Run 44117365174 **SUCCESS** on `ceb9da5ee74409496439b9786f5132ee6ab282fb`; all workflow stages passed, including 120 backend tests and the artifact upload.
- Downloaded installer SHA-256 `a3f7898703dc68111c715f65ef888699415882dcc732a41ee48fee49a4c31753`, size 19,771,386 bytes; both match the run's manifest. Installer signature: `NotSigned`.
- Manifest HEAD matches the workflow commit. Git-blob digest `3987ed16fd4d12ab75b59e4251b0b16fdef3595e1975d35d563d49c4dfd86b02` matches local calculation for 93 tracked source files.
- `worktree_status` names only Tauri-generated `gen/schemas/desktop-schema.json` and `windows-schema.json`; local targeted NSIS build succeeded and left tracked files clean. Source fingerprint is based on committed blobs so generated post-build files do not change the source identity.
- Hosted CI/source-artifact acceptance **PASS**; SmartScreen/MOTW **UNKNOWN** (no isolated VM/browser test). Sprint 16A **IN_PROGRESS** until SmartScreen criterion; Sprint 16B **IN_PROGRESS** with existing UNKNOWN cost/semantics; Sprint 17 **BLOCKED**.

## Isolated Windows security test status - 2026-11-17

- Current environment: Windows 11 Pro build 26300, hypervisor present, VMMS running, current user is not Administrator. `Get-VM` returned Access Denied; DISM's Sandbox feature query returned 740; `WindowsSandbox.exe` is absent. Docker WSL is not a separate Windows guest. No VM was created, no artifact was downloaded in a browser, no installer was run, and no security policy was changed.
- Official Windows Sandbox path is supported on Windows Pro but enabling the feature requires an Administrator session. Current isolated Windows 11 SmartScreen/MOTW criterion is **BLOCKED**, underlying test result **UNKNOWN**. Requires authorized admin access to a disposable Windows 11 VM/Sandbox with a clean checkpoint. Record the browser-downloaded Action artifact's Zone.Identifier and observe behavior without bypassing warnings.
- Existing hosted CI, manifest, source-blob identity and installer hash PASS evidence remains valid (run 44117365174). No CI repeat was needed.

## Sprint 16B closure determination - 2026-11-17

The mandatory acceptance statement and matrix were checked. Required executor lifecycle, cancellation, process cleanup, declared result/hash/replay protection, provider/model/usage provenance, real GUI, migration/restart and test evidence are PASS in the preceding records. The separate monetary field explicitly permits UNKNOWN when the provider reports `free_or_unpriced`; the acceptance requires distinguishing reported from estimated usage/cost, not access to an invoice. Generic semantic correctness without declared expected results is not a required criterion; declared-result checking is the supported contract. Sprint 16B is therefore **COMPLETED**; those limits remain documented. Sprint 17 stays blocked by Sprint 16A.

## Sprint 16A Sandbox browser attempt - 2026-11-17

The Windows Sandbox executable was available even though the prior environment audit had reported it absent. Current check launched package 0.8.114.0 and a real guest desktop with Edge under Windows 11 Pro; no elevation or security configuration change was used. The private Actions run 44117365174 returned GitHub 404 in unauthenticated Edge. Sign-in page is open; no credentials entered. No artifact bytes, in-guest hash, Zone.Identifier, or SmartScreen observation exists. Screenshot evidence: `docs/evidence/sprint-16a/sandbox-private-run-44117365174-unauthenticated.jpg`. Sprint 16A remains BLOCKED pending user-authenticated browser access; Sprint 17 remains BLOCKED.
