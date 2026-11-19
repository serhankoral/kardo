# Repository instructions

## Architecture guardrails

- Codex CLI/app-server is the primary AI engine. Do not implement a replacement agent loop or parse Codex terminal TUI output.
- Keep task, memory, routing, authorization, and token policy in Kardo's orchestration layer.
- Preserve original model catalogs when extending them. Discover model IDs and reasoning capabilities from the installed Codex version; never assume an unverified ID or context size.
- Do not edit the user's global Codex configuration, hooks, credentials, Obsidian vault, or application data.
- Bind local services to loopback. Never log secrets or tokens.
- Keep OmniRoute inference and management credentials separate. Provider credentials forwarded to an external OmniRoute instance must not be entered until that instance's at-rest secret encryption is confirmed; do not silently change its global settings.
- User data must survive application upgrades and default uninstall.

## Implementation workflow

1. Read this file and the active `tasks/SPRINT-NN.md`.
2. Check the actual workspace and tool versions; do not infer availability from prior reports.
3. Implement only work whose sprint dependencies are complete.
4. Run the checks requested for the sprint and record exact results in `docs/progress.md`.
5. Do not mark a check successful unless it was run.
6. Do not install software system-wide, elevate privileges, enable paid services, use credentials, sign code, or publish/push without the required user approval.

## Sprint completion gate

- Do not begin a sprint while any acceptance criterion in a dependency sprint is missing, failed, unknown, or unverified.
- Before closing a sprint, compare every acceptance criterion with current source, test, runtime, or artifact evidence. Historical reports alone do not satisfy a criterion when current evidence is available and material.
- Keep the sprint `IN_PROGRESS` while an actionable item remains. Mark it `BLOCKED` only when progress requires a user decision, credential, external permission, or unavailable environment; record the exact prerequisite and stop dependent sprints.
- Do not weaken, silently defer, or relabel an unmet criterion as complete. Finish the missing work in the same sprint where possible, rerun only the affected checks, and update the task file, `docs/progress.md`, `Plan.md`, and handoff before advancing.
- A sprint may explicitly document a non-goal only when its approved task scope excludes it. Unfinished work that its task or product acceptance requires remains a blocker.
- Apply this gate to the whole dependency chain: do not begin or mark a later sprint complete to absorb unresolved acceptance work from an earlier sprint. Reopen the owning sprint, finish its gap, and rerun only the affected verification before advancing. An explicitly excluded or externally blocked item must be recorded with its owner, prerequisite, and dependent-sprint impact; it is not silently counted as complete.

## Quality

- Pin application dependencies and toolchains.
- Use argument arrays for subprocesses and timeouts for external processes.
- Keep migrations versioned and test upgrade paths before changing persistence contracts.
- Update module contracts, security notes, and ADRs when architecture changes.

## GitHub delivery gate - 2026-11-17

- The user reports that `serhankoral/kardo` was deleted. Verify the current remote state before relying on earlier reports. Do not recreate the repository before final delivery unless the user explicitly revises this timing rule.
- Preserve the local Git history and all existing worktree changes. Do not reset, rewrite history, commit, or push; the user requires one final batch.
- Hosted CI requires a repository with a pushed workflow revision. An empty private repository alone cannot execute the project workflow. Keep hosted CI BLOCKED while commits/push are deferred; do not create an empty repository as a substitute for a CI run.
- At final delivery, recreate `serhankoral/kardo` as Private, then perform the authorized sanitized batch publication and release workflow. Never claim hosted CI or artifact equivalence before an actual run.
## GitHub deployment authorization update - 2026-11-17 (supersedes prior timing rule)

- The user explicitly authorized early creation of `serhankoral/kardo` as Private, safe initial source transfer, scoped commits/pushes, and any follow-up commits required for Hosted CI. The repository has now been created Private. Do not treat this authorization as permission to publish a stable release or change visibility.
- Preserve all existing history and worktree changes; no reset, rewrite, or force-push. Push only the audited `main` branch and only after staged secret review.
- Hosted CI has not passed until the actual GitHub Actions run completes. If a correction is needed, make the smallest change, add a regular commit, push, and rerun only the necessary workflow.

## Hosted CI manifest correction - 2026-11-17

- Run `44108834610` completed the backend suite, frozen backend smoke, frontend build, Rust check, NSIS package, and installer hash/signature check, but failed while the Python manifest script invoked `powershell.exe` to query Authenticode. The artifact upload was skipped.
- The manifest now consumes a strict three-artifact Authenticode status JSON produced by the workflow's existing `pwsh` step. Missing/extra keys or non-string statuses fail closed; the manifest still requires every status to equal `NotSigned`.
- Before a correction commit/push, run the local manifest path against the existing three binaries and inspect staged content for secrets. Then trigger a new hosted workflow. Keep 16A open until the hosted artifact and manifest are downloaded and their hashes/source identity are verified; SmartScreen/MOTW remains UNKNOWN without the isolated VM test.

## Artifact source mapping follow-up - 2026-11-17

The uploaded installer from run 44112905907 matched the manifest hash/size and run commit. However, manifest `worktree_dirty=true` left the clean source mapping unresolved. The manifest generator now hashes tracked Git blobs at `HEAD` and records dirty worktree paths. After local diff/secret review, commit/push and run Hosted CI once more; inspect those paths before accepting source/artifact integrity. Sprint 16A stays open and Sprint 17 blocked until this and SmartScreen/MOTW evidence are resolved.

## Hosted CI/source fingerprint evidence - 2026-11-17

Run 44117365174 succeeded; the downloaded installer matched the manifest size/hash. Manifest HEAD and Git-blob source digest matched local `ceb9da5` (93 tracked files). Build-generated dirty paths are only the two Tauri schema files. CI/source artifact mapping is PASS. SmartScreen/MOTW is still UNKNOWN, so Sprint 16A stays open; 16B stays open; Sprint 17 blocked. No stable Release created.

## Current closure checkpoint - 2026-11-17

Sprint 16B has been re-audited against its mandatory matrix and is COMPLETED. Exact provider billing remains UNKNOWN as permitted when usage is `free_or_unpriced`; arbitrary-task semantics without expected outputs are a documented limitation. Sprint 16A is BLOCKED because this Windows 11 Pro host is not elevated, Hyper-V VM listing is Access Denied, Windows Sandbox is not installed, and no isolated Windows guest/browser test was available. No security setting changed. Sprint 17 remains BLOCKED.

The current global notify key is absent. Latest hook warning is from live PID 4008's stale after_agent/legacy_notify state. A new isolated read-only CLI run returned READY/exit 0 with no hook warning. Do not terminate PID 4008 while it hosts the active session. Restart the Codex host normally; legacy computer-use turn-ended notification remains disabled until a supported non-command-line delivery path is available.

## Sprint 17 closure - 2026-11-18

Sprint 17's required installer/lifecycle/integrity/SBOM/formatting and current-package Edge HTTPS/MOTW/default-security observation criteria have evidence and are recorded COMPLETED in `tasks/SPRINT-17.md`. The exact unsigned test package was Edge-downloaded in Windows Sandbox; ZIP and EXE carried ZoneId=3 and hashes matched. The guest was SAC Evaluation, not Enforcement. A generic unsigned-publisher Windows Shell warning was observed and canceled; no SmartScreen-specific reputation verdict or SAC Enforcement behavior is claimed. Do not change security settings or click through warnings for this evidence. Sprint 18 is IN_PROGRESS; do not create a stable Release until its clean Windows acceptance matrix is satisfied.

## Sprint 16A Windows Sandbox browser attempt - 2026-11-17

The current session supersedes the earlier note that Sandbox was absent. `WindowsSandbox.exe` and package 0.8.114.0 are available; a real Windows 11 guest and Edge browser launched without changing settings or elevating. The Private GitHub Actions run returned 404 while unauthenticated; Edge is left at the GitHub sign-in page. No credential was supplied, and no artifact was downloaded. Therefore installer SHA inside guest, MOTW, and SmartScreen/AppControl outcomes remain UNKNOWN. Screenshot is `docs/evidence/sprint-16a/sandbox-private-run-44117365174-unauthenticated.jpg`. The required next prerequisite is user authentication inside that Sandbox browser; Sprint 16A and Sprint 17 remain BLOCKED.

## Sprint 16A Sandbox acceptance result - 2026-11-17

The authenticated Windows Sandbox Edge download and security observation supersede the unauthenticated attempt above. Run 44117365174 artifact ZIP SHA-256 `4C35B3208F6D4C64F09E901EAE8F63731E06EFC9FEAD75271616C7B68330B002`; extracted unsigned installer SHA-256 `A3F7898703DC68111C715F65EF888699415882DCC732A41EE48FEE49A4C31753`. ZIP and extracted EXE both had ZoneId=3. Smart App Control was in Evaluation mode (`VerifiedAndReputablePolicyState=2`), not Enforcement. No warning/block appeared when opened through Shell; installer launched Kardo and its backend. No security setting changed or warning bypassed. Evidence is in `docs/evidence/sprint-16a/sandbox-wsb-cli-20261117/`. Sprint 16A COMPLETED, Sprint 16B remains COMPLETED, Sprint 17 IN_PROGRESS. Do not claim SAC Enforcement was tested. No commit/push was made.

## Sprint 17 latest evidence checkpoint - 2026-11-17

Sprint 16A and Sprint 16B remain COMPLETED. Sprint 17 is IN_PROGRESS; Sprint 18 is NOT STARTED. The current Sprint 17 acceptance matrix in `tasks/SPRINT-17.md` supersedes older dated status lines, while preserving historical failure logs.

The current local test-only 0.1.1 installer passed clean Windows 11 Sandbox install and managed app/backend shutdown: SHA-256 `F844CCF38C2325BF081D7233DF3B764997736A4D9DA674FA03A8F8554E184E42`, source commit `c273ed9cb07ea0fb52e17f511ce3f3c87f59f742`, worktree fingerprint `0dde50a007954eecae6148d46615b3a1555a825b7d1323f2014bb5cfb2a04c3b`. Backend lifecycle JSONL records `shutdown_stdin_sent=true`, `exit_code=0`, `forced=false`; guest process count after close is zero.

Current package browser HTTPS/MOTW/default-security evidence is BLOCKED/UNKNOWN. SBOM/license inventory and deterministic generation PASS; full-text license notices/legal review remain UNKNOWN. Full `cargo fmt --check` FAIL due pre-existing formatting differences; scoped touched-code formatting is clean. No commit/push/release; no `dist` artifact changed. See `docs/evidence/sprint-17/` and `docs/sbom/`.

## Sprint 17 private artifact and rustfmt update - 2026-11-17

The authorized temporary artifact workflow is on Private-only branch `codex/sprint17-private-edge-test` at commit `757aacaaf9741c93d4bee3c6265bebcb585ec892`; it contains only the unmodified test EXE, identity manifest, and artifact workflow. Run `44171085929` passed; uploaded artifact SHA-256 and size match the candidate. `main` stays at `c273ed9` and no release was created.

Actual Sandbox Edge currently shows GitHub 404 while signed out. Await user sign-in, then download there and inspect MOTW and default security behavior. Do not treat the host-side artifact hash check as Edge acceptance. `cargo fmt --check` now passes after formatting only the required Rust sources, with no behavior changes. Sprint 17 IN_PROGRESS; Sprint 18 NOT STARTED.

## Sprint 18 current artifact verification - 2026-11-18

The Sandbox Edge download for run `44178302166` is verified: ZIP SHA-256 `70AEB9CC0830941C182FCEA8E12CC4717710B4EA794416BCB04E6B5B87CEA3E9`, EXE SHA-256 `C8FDB9450B73F0C6118056275F2CFB590D06AC60FC01581941A24842453A2955`; both ZoneId=3, EXE `NotSigned`, manifest match. The guest is SAC Evaluation, not Enforcement; SmartScreen-specific behavior is not claimed. Do not launch this 0.1.0 package over the existing 0.1.1 Sandbox install/data. Use a fresh guest or obtain explicit downgrade approval. Sprint 18 remains IN_PROGRESS; no stable Release until all mandatory criteria pass.

## Sprint 18 clean Sandbox rollover - 2026-11-18

The user authorized stopping only the previous Sandbox after its evidence was verified on the host, then starting a clean Sandbox. Preserve all host evidence and do not stop the new guest without user direction. The prior guest was stopped; new Sandbox ID is `7e3ac488-faf5-43d9-8dce-87051cf064b2`. Read-only baseline PASS is `docs/evidence/sprint-18/sandbox-run-44178302166/clean-initial-state.txt`: Windows 11 Enterprise 26100, no Kardo install/data, uninstall registration, or running Kardo process.

The Sandbox guest display is inaccessible through CUA and `wsb connect` surfaced the host terminal. Do not repeat those UI methods. User must use Edge in the visible guest to sign into GitHub and download run `44178302166` artifact `14371807608`. Stop if any security warning appears; do not bypass. After the user confirms the download, verify guest ZIP/EXE hashes and ZoneId, then ask for action-time confirmation immediately before launching the unsigned installer. Sprint 18 remains IN_PROGRESS; no release.

## Sprint 18 local OmniRoute host checkpoint (2026-11-18)

The host OmniRoute 3.8.53 data-dir key was configured persistently using the already-existing key after protected backup; the active configuration is loopback-only. The user explicitly approved correcting ACLs on `C:\Users\Serhan\.omniroute` and `%APPDATA%\omniroute` for Serhan, SYSTEM, and Administrators. Doctor confirmed encrypted sample decryption and SQLite integrity after restart; populated provider credential fields were migrated via OmniRoute's update API and verified encrypted. Do not treat the `Test` gateway API key (`manage` scope) as an `admin` Access Token. This is host-level evidence only; Kardo Settings live synchronization, provider inference, and clean Sandbox provisioning remain open. Keep Sprint 18 IN_PROGRESS until the full task matrix passes.

## Sprint 18 live bridge checkpoint (2026-11-18)

Later live evidence supersedes the host-only checkpoint above: Kardo's FastAPI management bridge completed a reversible local Ollama lifecycle with secret redaction and returned the true `valid` result as success after a compatibility fix. A short local inference also passed with the separate inference-only credential. These checks did not launch the packaged desktop UI or complete clean Sandbox/release acceptance; keep Sprint 18 IN_PROGRESS until its full matrix passes.

Provider ownership follow-up rejects duplicate-key provider upserts, fails closed when the key mask is absent, and avoids deleting an already tracked provider after an ID collision; focused tests pass. The current Sandbox window is minimized and inaccessible through the documented CUA API. Await visible guest access to continue current-artifact acceptance; do not bypass warnings. Sprint 18 remains IN_PROGRESS.

Supporting backend checks for task/resume and memory passed 22 tests; installed-app persistence remains UNKNOWN pending packaged UI restart verification. The user will restore Sandbox visibility and complete the artifact download.

The installed OmniRoute GitHub OAuth device-code route is its own client/database flow; do not infer Kardo authorization from its presence. Kardo now has a fixture-tested, tool-free official Copilot SDK connectivity probe; live OAuth/connection and task execution are still unverified/unintegrated.

## OmniRoute external runtime packaging guardrail — 2026-11-18

The pinned OmniRoute 3.8.53 upstream package declares MIT but carries 177 npm dependencies and release-specific lifecycle scripts. Do not install it globally, run npm package lifecycle scripts, or silently grant script allowlists as part of Kardo setup. Any app-owned installer must pin and verify the full runtime/dependency artifact, preserve required notices, isolate its data/keys from host OmniRoute, and supervise/rollback its own process before clean-install acceptance can pass. See `docs/omniroute-integration.md`.

## OAuth integration boundaries

- Use only provider-documented OAuth and SDK interfaces. Keep each provider's token store isolated and never import credentials from another CLI/app or OmniRoute's private database.
- A GitHub Copilot OAuth account connection is not Copilot SDK execution or an OmniRoute provider account. Keep those states distinct in code, UI, and acceptance evidence.
- Do not implement Google Antigravity access through third-party flows while its published terms prohibit it.

## Sprint 18 environment boundary update — 2026-11-19

Keep the developer-host OmniRoute and Sandbox guest strictly separate. Current host data uses C:\Users\Serhan\.omniroute\.env; the npm module .env is inactive for STORAGE_ENCRYPTION_KEY and its separate ACL was not changed. Do not copy host keys, provider credentials, or host API endpoints into the Sandbox. The v3.8.54 guest executable was user-started, but its local 127.0.0.1:20128 listener did not respond; do not mark Sandbox connectivity PASS from process presence alone. Do not bypass Edge reputation warnings or Windows Application Control. A guest PowerShell shortcut opened an Administrator shell; it was closed without commands. Continue only through an unprivileged guest install route or a user-approved elevation, and do not change the host OmniRoute installation.

Hook follow-up: read-only logs attribute the 2026-11-18 repeated after_agent/legacy_notify failure to stale process state; current hook files have no active legacy entry and no match is logged on 2026-11-19. Preserve the active Codex session; do not force-terminate or alter global hooks without fresh evidence.



### OmniRoute desktop-window follow-up — 2026-11-19

After the initial local-port refusal, the OmniRoute title window appeared in Sandbox with a blank black WebView; waiting and Ctrl+R did not make the dashboard usable. The three background processes are not evidence of a healthy service. Guest port 20128 remains unverified/unavailable; do not mark the install/connectivity criterion PASS. Full evidence: `docs/evidence/sprint-18/revalidation-2026-11-19-omniroute-host-and-sandbox.md`.
