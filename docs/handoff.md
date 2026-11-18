# KARDO handoff

**Updated:** 2026-11-16
**Branch:** `work/sprint-05-omniroute`
**Current sprint:** 16B — AI Prompt Orchestrator (**IN_PROGRESS**)
**Commit policy:** batch commits at final delivery; do not commit or push during sprint work.

## Current verified position

- Sprint 00–15 are recorded complete in their task files. Sprint 01's earlier 10/10 GUI lifecycle evidence is preserved; its original Wry callback failure root cause remains UNKNOWN.
- Sprint 13–15 task files record their detailed completion evidence. Known limitations include unavailable WSL workload distro, absent desktop approval grant UI, and no live Gemini OAuth/API use without a user-owned Cloud OAuth client.
- Sprint 16 added an authenticated API integration test spanning task creation, exact one-use execution approval, task completion/event history, project-scoped SQLite memory save/search, and Mem0 no-consent denial.
- Sprint 16's temporary SQLite load benchmark completed 100 concurrent task+memory operations on four workers: p95 163.312 ms, 2.122 s total, `tracemalloc` peak 310,634 bytes, within documented budgets. This is not a whole-process RSS or production capacity claim.
- Full backend suite: 89 passed. `pip check`: no broken requirements. Frontend uses locked Vite 7.3.8/esbuild 0.28.2; `npm run build` passed and `npm audit` reported zero vulnerabilities. `cargo check --locked` passed.
- Sprint 16 is complete under its stated acceptance: full local checks pass and remaining risks are assigned to future release gates. RustSec `cargo-audit 0.23.0` exited 0 after scanning 445 crates; it reported GTK/Linux-only `glib 0.18.5` unsoundness and unmaintained `proc-macro-error 1.0.4`, both absent from the Windows x64 graph. They remain disclosed for non-Windows target claims.
- The Codex Executor workflow is now wired to the app-server adapter, but authenticated live execution remains unverified because KARDO's isolated Codex home is signed out. Desktop approval grants outside this task flow and signed/clean Windows installer remain release blockers tracked in `docs/security.md`.

## Next actions

1. Continue `tasks/SPRINT-16B-AI-PROMPT-ORCHESTRATOR.md`; validate every acceptance criterion before closing it.
2. Keep Sprint 16A blocked until an authorized runner owner and signing identity/key custody decision exist; do not weaken Windows security policy.
3. Do not start Sprint 17 until its dependency and the separately required Windows build/signing path are satisfied. Do not publish or push before final delivery.

## Preserved project state

- Existing checkpoint commits `990d05a` and `449c277` remain untouched.
- No commit or push was made for the current work. User-entered credentials and user/global Codex, OmniRoute, Obsidian, and application data were not copied into these records.
- The Python system-interpreter test attempt failed because the system interpreter lacked project dependencies; the project `.venv` run passed. Keep this distinction visible.

## Sprint gate update — 2026-11-16

- The dependency-chain gate is explicit in `AGENTS.md` and `Plan.md`: do not advance or mark a later sprint complete while earlier required acceptance work is unresolved; reopen the owning sprint and close the gap first.
- Audit of task documents `SPRINT-00` through `SPRINT-14` found no unchecked criterion in their recorded acceptance sections. This is a document audit only; historical tests were not rerun.
- Product-level limitations are separately tracked: live authenticated Codex execution/approval, live Mem0 and real vault, actual elapsed scheduler intervals, WSL workload on this host, and the intentionally read-only Sprint 14 approval boundary. Sprint 16B remains IN_PROGRESS with Executor lifecycle and other acceptance evidence outstanding. No Sprint 17 advancement.
- No build/test was run for this documentation update. Commits remain deferred to final batch.

## Sprint 16B continuation — 2026-11-16

- Executor implementation now handles success, failure, cancellation, timeout/incomplete, bounded/redacted output, executor-turn token usage, and terminal task/run state. It uses a one-use execute approval bound to task request, approved plan digest, and canonical workspace. App Server approval requests remain fail-closed.
- Project `.venv` backend suite: **101 passed**. Focused App Server fixture tests cover runtime lifecycle/cancel/timeout/failure/usage/redaction and API execute/cancel/restart persistence. `npm run build` PASS; `cargo check --locked` PASS; `git diff --check` PASS before the final documentation edits.
- Tauri GUI launched on Windows: backend schema 12 connected, OmniRoute health `healthy`, and one queued GUI test task was created (`2b976181-8788-486f-ba1e-d17a93354454`). Codex status verified as `signed_out`. No live Codex inference or project mutation occurred.
- Tauri backend child process allowlist now retains only `APPDATA` and `USERPROFILE` in addition to its prior narrow variables so it can find the official CLI script and safely compare its isolated home to global `~/.codex`. Sanitized-environment status returned `signed_out` without an API error.
- Still open: live authenticated Codex turn, per-task model-group selection, OmniRoute inference/provider/model/usage reconciliation, real GUI execution/progress/result/cancel/shutdown, and process-tree evidence. Fixture Codex usage is not OmniRoute usage. No paid inference was triggered; no credentials were copied.
- Sprint 16B remains **IN_PROGRESS**. Sprint 17 is not started. Commits remain deferred to final batch; no commit/push was made.

## Next actions

1. Complete official sign-in in KARDO's isolated Codex home, then verify a real executor turn through the desktop UI (without copying global credentials).
2. Bind task-level model-group choice to an actual OmniRoute route and capture provider/model plus provider-reported usage. Do not trigger chargeable inference until an authorized zero-cost route or spending ceiling is established.
3. Verify natural cancellation, persisted result evidence, backend shutdown, and the exact process tree in the same GUI run. Keep all acceptance states PASS/FAIL/UNKNOWN.
4. Update the 16B acceptance matrix only after reproducible evidence. Do not start Sprint 17 while any required item is UNKNOWN.

## Sprint 16B continuation note (2026-11-16)
- Added exact same-task duplicate suppression for the already-running approved plan/workspace; mismatched active execution is rejected. Focused regression: PASS (1/1). Complete backend suite after this code change: PASS (101/101).
- `git diff --check`: PASS. Worktree remains intentionally uncommitted under the user's final-batch commit policy.
- Acceptance remains open: real GUI task execution/cancel and process-tree shutdown are UNKNOWN; isolated Codex is signed_out; per-task model-group selection and OmniRoute inference/provider usage reconciliation are not implemented; real result correctness is UNKNOWN. No Sprint 17 work started.
## Sprint 16B OmniRoute route evidence (2026-11-16)
- Task Consultant can explicitly use Codex App Server (default) or OmniRoute through the saved `kardo-consultant` model profile. Non-streaming response data is schema-validated; actual provider/model/token/request/cost telemetry is separated from estimates and persisted in the Consultant result and token ledger. Missing fields remain UNKNOWN; zero reported cost remains ambiguous free_or_unpriced.
- Fixture integration checks the OmniRoute request and persisted provider-reported usage; full backend suite 104/104, frontend build PASS, Tauri `cargo check --locked` PASS. No external inference or credential was used in these tests.
- Still OPEN: real OmniRoute invocation and provider telemetry, authenticated Codex Executor lifecycle, task-level end-to-end GUI progress/result/cancel, result acceptance, and backend/subprocess shutdown. Sprint 17 remains gated. No commit/push.
## Sprint 16B live acceptance handoff (2026-11-16)

- Latest GUI observation: local backend Connected (schema 12), OmniRoute service healthy, Codex `signed_out`; GUI task `2b976181-8788-486f-ba1e-d17a93354454` remains queued. No live task execution was started.
- Connect Codex opened the official OpenAI sign-in flow and reached the personal-workspace consent/continue screen. Authorization was deliberately left unsubmitted; no credential was entered. The next live Codex test depends on user completion of sign-in/authorization in that browser window, followed by returning to the KARDO GUI. Do not copy global Codex credentials into Kardo's isolated home.
- No real OmniRoute completion was submitted: route billing/quota is unknown, so chargeable inference is not safe without an established free route or spending ceiling. Fixture checks do not prove live provider usage.
- Automated evidence remains: backend suite 104/104; desktop `npm run build` PASS; `cargo check --locked` PASS; `git diff --check` PASS. Python emitted non-failing closed-socket ResourceWarnings during the full suite.
- Sprint 16B acceptance: automated executor lifecycle/cancellation/deduplication PASS; live executor and process-tree results UNKNOWN; GUI task creation PASS, group selection FAIL (not implemented), real execution/progress/result/cancel/shutdown UNKNOWN; provider telemetry fixture PASS and live telemetry UNKNOWN. Overall IN_PROGRESS. Sprint 17 not started. Worktree remains uncommitted per final-batch commit policy.


## Sprint 16B live Executor continuation (2026-11-16)

- Codex status later showed `connected ? chatgpt` in the actual Tauri GUI. Live task `258d02aa-e3e9-444c-8f98-a8626bf7f737` passed Planner analysis, explicit plan approval and Executor start in the project-local ignored workspace `E:\Kardo\.codex\sprint16b-executor-probe`.
- The task **failed in substance**: the command tool denied the write as blocked by policy; the response said no file was created and no verification was run. Independent byte/path check found the target absent. The old backend record incorrectly persisted task `completed`, orchestration `completed`, and prompt `succeeded`; the exact denial text was missing from the Executor refusal classifier.
- Fixed the classifier and added a regression string for this exact live output. Targeted classifier + Sprint 16 integration tests: **2/2 PASS**. No second live turn has been used to check the patch; no full test/build was repeated. `git diff --check` emitted only Git's LF-to-CRLF normalization notices.
- Live Codex App Server reported token counters, but this is not OmniRoute provider usage; model and cost are UNKNOWN and aggregate ledger provenance is estimated. No live OmniRoute inference was sent. Task model-group selector remains absent (FAIL). Live cancellation, PID/descendant snapshot, natural shutdown, and successful independently verified result remain UNKNOWN.
- Prior failed attempts (App Server permission request and TEMP path policy block) were not repeated unchanged. This new project-local attempt outside TEMP was the discriminating run and was also blocked by policy. Do not bypass or weaken that policy. Investigate only supported permission/configuration paths; do not alter global Codex config or credentials.
- Sprint 16B remains IN_PROGRESS; Sprint 17 has not started. Existing broad worktree changes are preserved, no commit/push; batch commits remain deferred to final delivery.

### Next actions

1. Resolve the command-execution denial through a supported, workspace-scoped mechanism without disabling/bypassing security. Re-test only after a code/config change that explains the denial.
2. Add Executor task-level model-group routing only when the selected group resolves to a real provider route and the live cost/quota policy is established; fixture data is not live provider evidence.
3. On a successful, bounded GUI run, independently verify result bytes/content, test cancellation and snapshot the backend PID tree in the same lifecycle, then confirm natural shutdown.
4. Keep Sprint 16B open and do not start Sprint 17 while any mandatory criterion is FAIL or UNKNOWN.


### Sprint 16B refusal-classifier regression follow-up

- The App Server fixture now reproduces the exact command-policy denial output from the live attempt; the runtime-level test asserts `failed` / `executor_refused`. Corrected focused suite passed **3/3**: executor lifecycle (including policy denial), refusal classifier and Sprint 16 integration.
- One initial unittest invocation named nonexistent class `AIOrchestratorTests`, so discovery failed before tests ran. The correct class `PromptOrchestratorTests` was invoked and all three tests passed. This command error is disclosed; it was not a product test failure.
- Live GUI verification remains failed until a supported command-permission path is available. No security policy was weakened.


## Live GUI Executor, cancellation and restart verification (2026-11-16, latest)

- Implemented a supported one-turn App Server approval bridge for Executor command requests. Approval is accepted only for a plain `accept` decision in the active one-use Executor lease, matching turn/thread and approved workspace; persistent/session approvals and policy amendments remain denied. Planner/Consultant and out-of-scope requests remain fail-closed.
- Focused post-change suite: **3 passed**: `test_executor_lifecycle_cancellation_timeout_and_secret_redaction`, `test_isolated_home_unsupported_version_and_approval_fail_closed`, and `test_task_approval_completion_and_scoped_memory_share_app_database`. Fixture coverage includes success, failure, timeout, cancellation, scoped approval and out-of-scope denial.
- Real GUI Executor task `ff03809d-9f39-41fb-bb6f-ebac12da9793` passed planning, explicit plan approval, execution and terminal completion through Codex App Server. Two command approval requests were accepted. App Server turn `01a1e5a0-9d8f-7982-89a4-51623e58deed` completed. Independent local verification found only `executor_write_probe.txt` in the probe workspace, exactly 27 bytes and byte-equal to `KARDO_SPRINT16B_EXECUTOR_OK`; SHA-256 `E9B8CC71E1CC21DC4FDA371D8D93700BADFB6C2E15A16A3687CB736D752C2609`. The run's generic `task_result_validation` remains UNKNOWN; this separate byte check is the result evidence.
- Real GUI cancellation task `33004f2d-cd5c-4288-b91e-8f450c2fdac4` ran a bounded 120-second no-op sleep. Before cancellation the process snapshot recorded Codex PID `16544`, PowerShell PID `19548`, sleeper PID `19144`; cancellation from KARDO before expiry produced task `cancelled`, prompt run `cancelled`, orchestration `blocked` with `task_cancelled`, and Codex turn `interrupted` (`01a1e5a3-08d2-7442-901d-cef902d49c1a`). A post-cancel snapshot found none of those task processes. Cancellation was not recorded as success.
- Natural application close removed the owned `kardo-desktop.exe` and Python backend process tree without force termination. After reopening the desktop app, `/health/live` returned `{"status":"ok"}` and KARDO displayed the persisted completed and cancelled tasks. The dev frontend initially was unavailable because Vite was stopped; starting the local Vite server restored the UI. This was a developer-run GUI, not an installed-package test.
- Live Codex usage outcome records provider `codex-app-server`, reported input/output counters, model `UNKNOWN`, and cost `UNKNOWN`; budget/ledger estimates remain separately marked estimated. No live OmniRoute completion was sent because no free route or spending ceiling was verified. OmniRoute live model/provider/token reconciliation remains UNKNOWN.
- GUI gap remains: global OmniRoute routing-profile controls exist, but no task-level model-group selection is bound to the Executor request; Executor continues through Codex App Server. This required GUI acceptance is a **FAIL**, not a cosmetic omission.

### Latest Sprint 16B acceptance matrix

| Criterion | State | Evidence / gap |
|---|---|---|
| Executor start, progress, success/failure, timeout and persisted state | PASS with limits | Live GUI success and task-state persistence across app/backend restart; fixture covers failure and timeout. No live timeout run. |
| Live cancellation is non-success and launched resources close | PASS | GUI cancellation before 120-second expiry; task/run cancelled, turn interrupted, sleeper and Codex task PIDs absent afterward. |
| Verifiable result and duplicate protection | PASS with limits | Independent 27-byte file equality/hash; automated tests cover duplicate suppression. Run record's generic validator remains UNKNOWN. |
| OmniRoute provider/model/token reconciliation | UNKNOWN | Fixture coverage passes. No live completion because route cost/quota was not verified; live Codex is another provider and model remains UNKNOWN. |
| Real GUI create, group selection, execute, progress, result, cancel and shutdown | FAIL | Create/plan/approve/execute/progress/result/cancel/shutdown and restart persistence passed through real GUI, but task-level model-group selection is absent and execution is not bound to an OmniRoute group. |
| Actual usage/cost separated from estimates | PASS with limits | Live Codex counters are marked reported; model and cost remain UNKNOWN; estimated ledger is separate. OmniRoute live telemetry is UNKNOWN. |
| Overall Sprint 16B | IN_PROGRESS | Required GUI group binding and live OmniRoute reconciliation remain unresolved. Sprint 17 remains gated. |


## Sprint 16B handoff ? 2026-11-16 latest

- Latest change persists the Planner model group on each task. UI create -> Tauri `task_create` -> backend `TaskCreateBody` -> task request now carries the group; analysis resolves it from the saved task and rejects a conflicting override. Legacy task records without the field default to Codex. Regression coverage is in `apps/backend/tests/test_ai_orchestrator.py`.
- Verified: backend full suite **106/106 PASS**; `npm run build` PASS; `cargo check --locked` PASS. One non-failing Python closed-socket `ResourceWarning` occurred. Initial test commands with a wrong venv path failed to start; corrected command used `apps/backend/.venv`. No commit/push.
- Real GUI task `820ca22c-b3ab-48c9-92cf-7da011e5e63d` produced a validated Codex plan and awaits approval; local DB run is `b90d7750-881f-4d9b-b448-89e1536d574a`, provider `codex-app-server`. It does not prove OmniRoute. A prior local-profile attempt found no compatible Ollama model and sent no completion. Do not classify either as live OmniRoute success.
- Earlier real GUI Executor success/cancel/process cleanup/restart evidence remains documented in the task file and progress history. The new persisted group pathway has not been exercised in a fresh GUI run since this patch.
- Remaining acceptance blockers: live GUI selected-group persistence (UNKNOWN); live OmniRoute provider/model/reported usage and cost reconciliation (UNKNOWN); provider telemetry can only be verified by an authorized charge-safe route or a user-approved spend ceiling. Keep cost UNKNOWN where route telemetry is absent/unpriced. Sprint 16B stays IN_PROGRESS; do not start Sprint 17.
- Next: when safe provider billing conditions are established, run one live GUI task with a saved OmniRoute group, verify the persisted task group, planner route metadata and actual usage/cost, then separately verify Executor progress/result/cancel in the same controlled GUI lifecycle. Do not repeat previous successful executor/cancel probes without new code or evidence need.

## Sprint 16B handoff - 2026-11-16 latest

- Latest real GUI end-to-end task: `95c6b3cf-3da1-4c6b-9bd3-ff344bf8b4a3`, saved `model_group=kardo-local`; OmniRoute provider `ollama`, model `qwen2.5:1.5b`, request `6f5e8edc-b50d-41f7-ad08-04c840d778ca`, reported input/output 272/165. The matching Planner usage row is `reported`. Provider cost says `0.0000000000` / `free_or_unpriced`, with no independent tariff verification.
- Actual Planner generated a valid plan after prompting with the full schema and canonical example. The approved Codex App Server Executor ran to completion in the GUI; turn `01a1e5f4-e07b-77a1-b56c-9d2bd43cefa0`. Exact workspace file `result.txt` is 20 bytes including newline, `KARDO_LOCAL_JSON_OK\n`, SHA-256 `65C3FA028AD205843CAA363ED7E321ED844AEB513BABECF35375F398E923D4C8`. App-level generic `task_result_validation` still says UNKNOWN.
- Earlier live Planner failures are retained: `d2c6064d-7602-4fba-a0d4-d40727dfab90` invalid JSON; `a3173b3c-0e1f-4111-82c0-218a84eeb7c6` schema invalid. Neither was executed. Usage was preserved on the schema-invalid response.
- Fixed final aggregate usage double-counting by summing durable per-operation records after execution; aggregate provenance is `reported` only when all component usage rows are reported. Focused regression `test_authenticated_api_prepares_and_lists_run_without_leaking_context_in_run_record`: 1/1 PASS. Historical pre-fix record remains unmodified; components sum to 19,394 input / 219 output, reported, while old aggregate row has 19,684/219 estimated.
- Other focused checks: OmniRoute transport/JSON-mode 11/11 PASS; Planner prompt/usage/failure-path 3/3 PASS; `git diff --check` PASS. Earlier full backend suite 106/106, desktop build and cargo check remain previous evidence; latest changes were Python-only with targeted tests.
- App closed naturally; owned Tauri dev session exit 0; no current GUI/backend/Vite listener. Existing unrelated old orphan groups remain preserved. Latest Executor PID-tree snapshot is UNKNOWN. Prior GUI cancellation proof remains available.
- Sprint 16B remains IN_PROGRESS; unresolved evidence: app-level semantic validation marker UNKNOWN, latest Executor child-PID snapshot UNKNOWN, cost unpriced. Sprint 17 NOT STARTED. Preserve the broad worktree; do not commit or push (user wants final batch).


### GUI group persistence evidence ? 2026-11-16

- Fresh rebuilt GUI task `3cba95c9-c6c2-44d9-a374-0e25e67ad074` was created with `OmniRoute / kardo-planner` selected. Its persisted `request_json` contains `model_group=kardo-planner`; status `queued`; prompt-run count 0. Real GUI group selection/persistence is now **PASS** without inference.
- The GUI closed naturally; owned Tauri dev session exited 0; no Kardo GUI or Vite 1420 listener remained.
- Live OmniRoute plan/completion and actual provider telemetry remain UNKNOWN. Full same-task GUI analysis+executor+cancel with the newly saved group remains to verify.

### Sprint 16B continuation checkpoint — 2026-11-16

- Real GUI saved-group evidence is PASS: task `3cba95c9-c6c2-44d9-a374-0e25e67ad074` persisted `kardo-planner` in `request_json`, queued, with no inference run. GUI/dev process shutdown was natural and verified.
- Read-only OmniRoute catalog: 708 models; no Ollama models; cloud profiles are `auto` combo routes; no price metadata. No live inference sent. `kardo-local` remains unavailable in the current catalog.
- New failure-audit behavior: if OmniRoute credentials/catalog/profile/model resolution fails, persist a `blocked` run including `reason_code` and `route_profile`, while making no budget reservation and no inference call. Duplicate requests are suppressed. Targeted backend orchestrator tests: **13/13 passed**. `git diff --check`: PASS, with only line-ending normalization notices.
- Remaining UNKNOWN: live OmniRoute provider/model/reported token/cost reconciliation and one complete same-task GUI flow through model-group selection, analysis, Executor, cancellation and shutdown. No charge-safe route was verified, and no spending ceiling was provided. Do not infer PASS from fixtures/catalog. Keep Sprint 16B IN_PROGRESS and Sprint 17 NOT STARTED.
- Existing worktree has extensive modified and untracked user/project files; preserve all. No commit or push; user directed commits be batched at final delivery.

### Sprint 16B backend EOF shutdown checkpoint — 2026-11-16

- Fixed `kardo_backend` supervisor EOF handling: a closed stdin pipe now requests orderly server shutdown, as does the existing explicit `shutdown` line. Blank lines are ignored.
- Added a subprocess test for stdin EOF. Focused `ProcessLifecycleTests`: **2/2 passed** after final code.
- Real Windows GUI was opened and closed with its window control. Tauri dev session returned exit code 0; new backend PID 15780 and Codex-runtime child 27412 disappeared; Vite port 1420 was no longer listening. No inference was triggered. Current GUI backend shutdown PASS.
- Audit also found older groups roots 10952, 20032, 9816 with Codex-runtime children 8812, 13180, 14076, created on 2026-11-15 and reparented after their original Tauri parents exited. The roots had no backend listeners; each helper had loopback listeners and >100s CPU. They remain alive because they could be active task/runtime state and are not owned by the current app. Do not count the earlier broad cleanup as proven; old-session cleanup remains UNKNOWN/FAIL. They were not terminated.
- Live OmniRoute telemetry is still UNKNOWN and no charge-safe route/spend ceiling is known. Keep Sprint 16B IN_PROGRESS; Sprint 17 NOT STARTED. No commits or push.

### Fresh GUI and supervisor EOF verification — 2026-11-16

- Backend stdin reader now shuts down on actual pipe EOF (parent loss), while still supporting the explicit `shutdown` line. Blank lines are ignored.
- `ProcessLifecycleTests`: 2/2 passed (normal shutdown and EOF shutdown).
- Actual Kardo desktop dev GUI launched and closed normally. Tauri session exit 0; new backend 15780 and Codex-runtime child 27412 absent; Vite 1420 absent. No model request. Fresh lifecycle process cleanup PASS.
- Older orphan groups (root PIDs 10952, 20032, 9816; child PIDs 8812, 13180, 14076) remain from earlier sessions. Their Tauri parents are absent, but child helper processes still have loopback listeners and >100 seconds CPU. They were not terminated because active runtime state cannot be excluded. Historic cleanup remains FAIL/UNKNOWN.
- Live OmniRoute usage/cost reconciliation remains UNKNOWN; no charge-safe route or spending ceiling verified. Sprint 16B IN_PROGRESS; Sprint 17 NOT STARTED.

### Sprint 16B real Codex Executor output evidence (2026-11-16)

- In the actual Kardo desktop GUI, created and ran task `9726ea88-24aa-4792-95a9-c6635661aee2` using the Codex App Server Executor. The task created only `.codex/sprint16b-result-evidence-20261116/result.txt`; independent local verification found exact requested bytes, 32 bytes, SHA-256 `6E1137487378817732D7E3DCAA0BCD288055375A25F2220A7528BDD9450A4E70`, and no other artifact in that isolated workspace.
- Read-only app database verification: task status `completed`; one `ai_prompt_runs` row, state `succeeded`, provider `codex-app-server`. Persisted redacted output evidence matched across task result and run outcome: SHA-256 `247ebfa53b2bb8181be31240ca42558dddf6f3048ecadd2b918af03bf4fab1e6`, 303 UTF-8 bytes. Result correctness remains `UNKNOWN` (hash proves output integrity, not semantic correctness). Usage fields were 18,507 input / 299 output tokens with provenance `estimated`; not provider-reported actuals.
- The GUI was closed using its window close action. Tauri dev session exited naturally with code 0; the GUI PID 6436, backend PID 26040, and Vite/esbuild processes were absent afterward. This run confirms real Codex task execution, persistence, output integrity evidence, and this run's clean shutdown. It does not verify cancellation, timeout, GUI progress rendering throughout execution, provider usage reconciliation, or semantic result validation.
- OmniRoute live inference remains unrun because the available cloud routes have no price metadata or enforceable spend cap; no verified zero-cost route was found. Historical orphan process groups from previous sessions remain unresolved.
- Sprint 16B remains `IN_PROGRESS`; Sprint 17 remains gated. No commit or push.

### Sprint 16B live GUI saved group and no-charge routing check (2026-11-16)

- In the actual Windows Kardo GUI, selected `OmniRoute / kardo-local`, created task `c4e8f2ba-e06a-46c9-a9eb-49dfe52e51af`, and used “Analyze with selected group.” The UI showed “Plan analysis: blocked.” Read-only SQLite confirmed the saved task request has `model_group=kardo-local`; exactly one run is `blocked` with `provider_id=omniroute`, reason `no_discovered_model_matches_profile`, `model_id=NULL`, input/output tokens NULL, and no usage provenance. No inference completion was issued. This is live GUI PASS for group selection/persistence and safe no-model blocking, not a successful provider run.
- Existing real GUI cancellation evidence remains PASS: task `33004f2d-cd5c-4288-b91e-8f450c2fdac4` transitioned to cancelled; its Executor turn was interrupted and process snapshot evidence in the sprint logs showed task Codex/PowerShell/sleeper PIDs absent after cancellation. Cancellation was not marked successful.
- Closed this GUI normally. Tauri dev terminal session exited with code 0. Current GUI/backend/Vite processes were absent afterward; the previously documented unrelated historical orphan groups remain present and untouched.
- No code changed during this GUI run, so no build or test was repeated. Sprint 16B stays `IN_PROGRESS`: live OmniRoute successful provider usage/cost reconciliation, charge-safe authorization/route, and actual semantic result validation remain unresolved/UNKNOWN. Sprint 17 remains gated. No commit/push.

## Sprint 16B handoff (2026-11-16)

Sprint 16B remains **IN_PROGRESS**. Sprint 17 is **NOT STARTED** and must remain gated.

Evidence: live GUI saved `kardo-local` Planner call and reported OmniRoute usage (Ollama/qwen2.5:1.5b, 272/165 tokens; operation ledger matches); explicit plan approval and Codex App Server execution reached `running` then `completed`; exact result file verified as 20 expected bytes, SHA-256 `65C3FA028AD205843CAA363ED7E321ED844AEB513BABECF35375F398E923D4C8`; separate real GUI cancellation ended cancelled/interrupted with its task PIDs absent; current desktop/backend shut down naturally (Tauri exit 0).

Checks: OmniRoute tests 11/11; Planner schema/usage/failure path 3/3; final aggregate regression 1/1; earlier full backend suite 106/106; desktop production build and `cargo check --locked` passed before the final narrow Python-only aggregate fix; `git diff --check` passed. No full suite/build repeated after that final fix.

Limits retained honestly: provider cost is `free_or_unpriced`; exact monetary cost is not known. Generic `task_result_validation` remains UNKNOWN for arbitrary tasks, though the acceptance artifact was independently byte-verified and its hash persisted. A PID snapshot for the latest successful Executor turn is absent; cancellation PIDs and current backend natural shutdown have separate evidence. Old orphan groups (10952/20032/9816 and 8812/13180/14076) remain untouched as a separate risk.

No commit or push. User wants commits batched at final delivery; preserve the broad worktree. Required next work within Sprint 16B is an explicit result-validation path for real task output and a controlled real Executor run with process-tree snapshots before and after completion/cancellation. Do not start Sprint 17 until both are evidenced PASS.
### Additional GUI recheck limit

A post-fix Tauri dev build completed and the GUI opened, but the OS exposed the Planner combo popup as a separate Edge WebView surface; the allowed computer-use retry could not target it. No new task or provider request was issued. The app was stopped and no current Kardo GUI or Vite listener remained. Treat this extra GUI retest as NOT COMPLETED; the focused aggregate regression passed, and the previous live run remains the GUI/provider evidence. This does not hide the failed retest attempt.

## Sprint 16B latest continuation — 2026-11-16

New code adds a user-declared expected file + SHA-256 result assertion and captures Executor descendant snapshots during turns and at shutdown. Verification: backend full suite **114/114 PASS**; artifact validation **2/2 PASS**; App Server fixture API artifact + running/closing process snapshots **1/1 PASS**; Windows Toolhelp child identity/close **1/1 PASS**; desktop production build **PASS**; `cargo check --locked` **PASS**.

A new real GUI task was not submitted. The model selector popup remained on an Edge WebView surface; clicks were rejected as non-target-window input and Escape reported no monitor. No task/provider request was issued in this attempt. Existing real GUI Planner usage, Codex execution/result bytes, cancellation, and natural backend shutdown evidence remain in the sprint task record. However, a new authenticated Codex turn persisting the added expected-artifact assertion and process-tree snapshots has not been observed: live post-change execution/process evidence is **UNKNOWN**. Provider cost is `free_or_unpriced`/unknown. Sprint 16B stays IN_PROGRESS; Sprint 17 is NOT STARTED. No commits/push; batch commit policy remains.
## HANDOFF � Sprint 16B completion (2026-11-17)

Current state: Sprint 16B **COMPLETED**; Sprint 17 **NOT STARTED**. User instruction is to keep commits batched for final delivery; do not commit or push during continuation. Worktree remains broadly dirty and all pre-existing user changes must be preserved.

Final evidence: backend full suite **116/116 PASS**; focused cancellation-run-state API regression **1/1 PASS**; desktop production build and `cargo check --locked` passed earlier in this continuation; actual Tauri GUI compiled/launched with database schema 13 and closed naturally with exit code 0. Real GUI task `fcf4bdad-023f-48f2-9548-47bfe2f5616e` exercised selected `kardo-local`, live OmniRoute Ollama `qwen2.5:1.5b` Planner (reported 272/165), approved Codex App Server Executor, progress, exact expected-artifact verification and process cleanup. Real GUI cancellation `e6f8fd97-f3b5-4e39-b13f-5173d8f254e6` persisted `cancelled` consistently across UI/task/orchestration/run, kept result null, and closed its process tree without forced termination. Migration 0013 preserves existing rows/foreign keys and admits the cancelled state. A stale top-level run outcome state was fixed and fixture-tested.

Remaining limits are explicit: the provider reports `free_or_unpriced`; exact monetary cost is UNKNOWN. Expected-file/hash verifies declared output bytes, not arbitrary semantic correctness. Pre-existing orphan groups from older sessions (roots 10952/20032/9816, helper PIDs 8812/13180/14076) remain untouched and are not attributed to verified runs. No security settings, dependency versions, credentials, or user data were changed by this continuation.

Next step when user authorizes Sprint 17: read its active task/dependencies under `AGENTS.md`; do not infer Sprint 17 completion from this checkpoint. Final batch commit policy remains in effect.

## HANDOFF � Sprint 16B final audit and current-code verification (2026-11-17)

Sprint 16B is **COMPLETED** and Sprint 17 remains **NOT STARTED**. The backend run-outcome state fix was checked against current persisted data, not only historical evidence. Older runs `fcf4...`/`e6f8...` retain top-level `executor_state=running`; they predate the fix and are not cited as proof of final state-field correctness. Current-code GUI success `c40c13fe-8ef5-4366-be83-7fd2d41ab5f8` has top-level/nested `succeeded`, verified expected file hash, and a clean Executor tree; current-code GUI cancellation `2e190dd5-8e65-48e8-be56-275be57279b8` has task/orchestration/run/top-level/nested `cancelled`, null result, `not_succeeded`, root exit 0/no force, and all recorded process PIDs absent afterward. Both app sessions closed naturally with Tauri exit 0.

Full backend suite: **116/116 PASS**; targeted cancellation API fixture: **1/1 PASS**; desktop build, locked Cargo check, and git diff whitespace check pass. Live usage reconciles provider-reported Planner 256/115 and Executor 17,273/59 to run total 17,529/174. Exact price remains UNKNOWN/`free_or_unpriced`. The unapproved mismatched Planner task `938c0ac4-0bbb-4d15-97b1-c6cd4fe8522f` had no Executor or workspace side effect; it is retained as an audit record. Older unrelated orphan groups remain untouched.

Do not commit or push: user requested commits batched at final delivery. Do not start Sprint 17 without the user's next sprint instruction.

## HANDOFF - 2026-11-17 pricing and release gate

User requested GPT-6 Luna unit rates as the common comparison basis for other identified models. Backend preserves provider-reported `cost_usd` and stores the benchmark separately in `estimated_cost_usd`, with basis `gpt_6_luna_reference_uncached_input` and version `openai-gpt-6-luna-benchmark-2026-11-17-v1`. Exact supported OpenAI GPT-6 model prices use the official price schedule; other identified model IDs use the Luna comparison rates. Unknown IDs/counts and >272K input remain without an estimate. Focused backend tests 15/15 pass. No live model call.

Plan state: Sprint 16B COMPLETED; Sprint 16A BLOCKED; Sprint 17 BLOCKED. Current-user certificate-store inspection found no Authenticode signing identity. No approved signing key custody/runner-owner decision is recorded. Do not bypass local Code Integrity or make a self-signed cert appear trusted. GitHub CLI session is authenticated; no git remote is configured. No installer/repository/workflow was created, no commit/push. Await approved runner/signing identity and custody decision before dependent release build.
## 2026-11-17 public source / Store signing handoff

- User authorized public source publication after removing API keys, tokens, credentials, and important/private operational data. Existing GitHub `serhankoral/kardo` is private and empty; local changes are uncommitted and no remote is configured. Do not expose the current local history/logs without a separate secret/privacy audit. Keep all commits batched for final delivery; no commit/push/visibility change occurred.
- Distribution choice: Microsoft Store MSIX is the no-fee signing route; Store signs accepted MSIX. Tauri's ordinary bundler produces EXE/MSI, not MSIX. A conversion/package path and clean Windows 11 acceptance remain unproven. Store signing cannot make standalone `Kardo-Setup-x64.exe` trusted.
- Microsoft Store account onboarding is currently described as no-fee but requires user identity verification; no account enrollment/submission happened.
- Environment: no MSIX Packaging Tool/MakeAppx/SignTool found in current-user checks; Tauri bundling is disabled; release backend sidecar is not packaged. Sprint 16A IN_PROGRESS; Sprint 17 BLOCKED. Next: implement a reproducible Windows build and package path, then prove sidecar launch, data persistence, upgrade/uninstall before any public push or Store submission.
## 2026-11-17 signing decision update

- User deferred code signing/certification. First create and test an unsigned Windows installer; revisit only if real Windows security behavior prevents install/use.
- Never disable or bypass SmartScreen, Smart App Control, Defender, or organizational policy. On the real Windows run record warning vs. hard block.
- MS Store/MSIX is a future option only. No cert, Store enrollment, signing, or submission work.
- Sprint 16A IN_PROGRESS for reproducible unsigned Windows build lane. Sprint 17 BLOCKED pending 16A acceptance. No installer built in this update.
## 2026-11-17 unsigned package test checkpoint

- PyInstaller 6.22.3 sidecar built and smoke-tested: loopback health, temporary database, stdin shutdown, exit 0. SHA-256 `1e05741bd2fbd67042302ad271369155b70b43d15bc01e24976f7c588db5316f`; unsigned.
- `cargo check --locked` PASS. NSIS Tauri build PASS, artifact SHA-256 `FA56C1541A106EFC868889C81D62C1A62064D9BA6FAD232F3CC850400D556A57`; 19,224,611 bytes; unsigned.
- Local silent install exit 0; bundled sidecar hash matched. Main window and backend descendant tree observed. Tauri ignored the attempted APPDATA environment redirection and created persistent app state at `%APPDATA%\app.kardo.desktop`; preserve it and do not delete. App closed via CloseMainWindow and process tree disappeared, but exit codes were not captured (UNKNOWN).
- The owned test uninstall exited 0; install directory was removed after a short delay and app database remained. Browser-download SmartScreen behavior is UNKNOWN because no Mark-of-the-Web was present and install was silent.
- Sprint 16A remains IN_PROGRESS; CI runner, clean-profile runtime proof, and exit-code evidence remain. Sprint 17 BLOCKED. No signing/certification, security changes, commit, or push.- `.github/workflows/windows-unsigned-build.yml` added with pinned actions and a read-only Windows build job; no credentials or signing step. It is unrun until the user-authorized final source publication; CI is UNKNOWN.
## GUI shutdown exit-code correction - 2026-11-17

- Corrected process-exit instrumentation captured process handles while alive. Installed build showed Kardo window, loopback listener, app exit 0, both PyInstaller backend parent/worker exit 0, no remaining descendants, forced=false.
- Reused fresh Kardo app-data directory created by earlier failed APPDATA-redirection test; clean isolated profile remains UNKNOWN. No inference/task execution. Preserve app database and Codex home.
- Owned test install uninstalled with exit 0, install folder removed, app data retained. One temporary test-only cache folder remains because recursive cleanup was rejected; left intact.
- Remote CI and browser-downloaded SmartScreen behavior UNKNOWN. 16A IN_PROGRESS; 17 BLOCKED.- Local candidate staged as `dist/Kardo-Setup-x64.exe`, 19,224,611 bytes, SHA-256 `FA56C1541A106EFC868889C81D62C1A62064D9BA6FAD232F3CC850400D556A57`, Authenticode NotSigned. CI stages the same name; no publication.

## HANDOFF - 2026-11-17 unsigned Windows package

Sprint 16B is COMPLETED. Sprint 16A remains IN_PROGRESS; Sprint 17 remains BLOCKED. Code signing/certification is deferred by the user.

Local unsigned NSIS installer `dist/Kardo-Setup-x64.exe`: 19,224,611 bytes, SHA-256 `FA56C1541A106EFC868889C81D62C1A62064D9BA6FAD232F3CC850400D556A57`, Authenticode `NotSigned`. Frozen backend sidecar smoke and install/GUI/backend natural shutdown/uninstall passed locally. App and both observed backend processes exited naturally with code 0; no observed descendants remained. User data created under `%APPDATA%\app.kardo.desktop` was retained and must not be deleted.

Manifest generation passed; `dist/Kardo-Setup-x64.manifest.json` records source input digest `1b216ce41d82a8b4e56e50d83b3c944d37d4889e1bd071b7530da66ca1cb576c`, build-recipe hashes, dirty worktree, tool versions, lock hashes, and artifact hashes/status. Workflow includes manifest generation/upload but hosted CI has not run. Remaining UNKNOWN: hosted build reproducibility, browser-downloaded SmartScreen/Smart App Control behavior, and a separate Windows-user-profile test. No signing, security change, commit, push, or publication. User requires all commits batched at final delivery.

Manifest digest correction: the final application-source tree digest is `37e1452c72ca9bf16692b5b4e45c8e45bebcc4587853e09bdf5f87dcf293929c`. The earlier digest `1b216ce41d82a8b4e56e50d83b3c944d37d4889e1bd071b7530da66ca1cb576c` included build-recipe/documentation files and is superseded; recipe hashes are now listed separately in the manifest.


## HANDOFF - 2026-11-17 hook and Sprint 16A audit

The reported Codex hook error is associated in local Codex logs with `after_agent` `legacy_notify`, not a project Git hook. The configured user-level notify command invokes the Codex computer-use binary with `turn-ended`; Codex passes a JSON payload as a command argument. A synthetic 188-character JSON payload succeeded, while a 40,183-character payload failed to spawn with WinError 206. This reproduces the Windows command-line length failure mechanism; the historical JSON length itself is not logged. The direct no-payload test returned code 1 with `missing turn-ended payload` as expected, and is not the historical failure. Windows CreateProcessW maximum command line is 32,767 characters including the null terminator.

No fix was applied to global Codex config/hooks because `AGENTS.md` explicitly protects them, and an executable wrapper cannot trim an argument that prevents process creation. Durable resolution requires the host to truncate or transport notify JSON outside the command line. No evidence points to Token Optimizer, Impeccable, or Git hooks.

Sprint 16A remains IN_PROGRESS; Sprint 17 BLOCKED. Workflow source/staged hash equality and manifest integrity check passed locally; installer is unchanged (`FA56C1541A106EFC868889C81D62C1A62064D9BA6FAD232F3CC850400D556A57`, NotSigned). Manifest was regenerated after the workflow hash-check edit. Hosted CI is UNKNOWN: no remote is configured and commits remain batched for final delivery. YAML parser/actionlint unavailable, so syntax was manually reviewed only. SmartScreen/AppControl remains UNKNOWN; perform the eventual MOTW download test in a disposable Windows 11 VM snapshot with default controls and cancel at warnings/blocks. Do not sign, bypass security, commit, or push.

## HANDOFF — Sprint 16A hook/workflow continuation (2026-11-17)

Latest: Sprint 16A IN_PROGRESS; Sprint 16B IN_PROGRESS per current user direction (historical completion evidence retained for re-audit); Sprint 17 BLOCKED. No commits or pushes; final-batch policy remains.

Codex `after_agent` `legacy_notify` failure is a Windows command-line payload length failure. Official Codex docs describe JSON as one command argument and provide no alternate file/stdin/IPC transport. Only global `notify` was removed under explicit task authorization after backup and verification; backup SHA-256 `e6b91a11423b169b163a4dfe046c92edee51a94b4477917e95cc6352f08605a1`. Other settings/hooks unchanged. New Codex process required; no after_agent retest. This temporarily removes the legacy computer-use turn-ended notification.

Actionlint v1.7.12 checksum/attestation verified; workflow validation PASS. Hash guard matching/mismatch behavior PASS. Existing local installer/manifest match; no rebuild. Hosted CI BLOCKED because local Git has no remote, GitHub repo has no default branch, and commits/push are deferred. GitHub CLI auth is active; existing `serhankoral/kardo` is Private and empty.

SmartScreen/AppControl remains UNKNOWN: Smart App Control Off; Code Integrity enforcement status 2=Enforced and user-mode status 0=Off. Hyper-V inventory was denied and Win32_DeviceGuard was queried from the wrong/unavailable namespace; no disposable VM verified and no browser/MOTW test run. Do not alter policy or bypass controls. Installer remains unsigned, SHA-256 `FA56C1541A106EFC868889C81D62C1A62064D9BA6FAD232F3CC850400D556A57`.

Next: obtain a safely owned Windows 11 VM/snapshot and hosted workflow execution after final batch commit/push authorization; re-audit all Sprint 16B mandatory criteria before advancing. Keep both sprints open; do not start Sprint 17.
## HANDOFF — repository deletion and sprint continuation (2026-11-17)

Current: Sprint 16A IN_PROGRESS; Sprint 16B IN_PROGRESS; Sprint 17 BLOCKED. GitHub `serhankoral/kardo` is deleted (confirmed by `gh repo view`); local HEAD `449c2775e5e1be4d6780654ab638db169ec1d646`, no remote, 95 worktree entries. Preserve all local history and edits; no commit/push/recreation. Recreate Private `serhankoral/kardo` only at final delivery.

CI is BLOCKED until a workflow revision is pushed. Empty private repo creation alone cannot run Actions; final-batch commit/push policy remains. Local actionlint/hash passes are not hosted CI evidence.

Hook: `notify` is absent from current config. Fresh ephemeral CLI session returned READY/exit 0. Existing long-lived process PID 4008 logged after_agent/legacy_notify WinError 206 at 13:47:55 UTC after the config edit at 13:38:42 UTC, indicating stale in-memory settings. Do not forcibly terminate; the workaround applies to newly started processes. `hooks.json` hash unchanged.

16B re-audit relied on existing evidence; no successful tests repeated. Executor success plus fixture failure/timeout/restart evidence, real cancellation/process absence, declared result byte/hash, and live local OmniRoute provider/model/tokens reconciled to ledger are recorded PASS. Actual cost is UNKNOWN; GPT-6 Luna benchmark calculation for 272/165 tokens is `$0.000109700000`, not a provider charge. Generic semantics for tasks without declared expected outputs remain UNKNOWN; maintain Sprint 16B IN_PROGRESS per user direction. 16A hosted CI BLOCKED; SmartScreen/MOTW UNKNOWN. Do not start Sprint 17.
## HANDOFF — authorized Private GitHub CI bootstrap (2026-11-17)

User authorized early Private repository creation, safe initial source transfer, scoped commit/push, and CI-fix commits; no stable release or visibility change is authorized. Repo `https://github.com/serhankoral/kardo` exists and is PRIVATE. Local `origin` is set; source not pushed yet. Branch `main` was created from existing HEAD `449c2775e5e1be4d6780654ab638db169ec1d646`; prior work branch/history preserved.

Secret audit: Gitleaks 8.30.1 scanned three reachable commits and all Git-eligible candidate files. Historical matches are test fixtures/redaction examples, not real credentials. A new token-shaped fixture was changed to an explicit placeholder; staged-diff scan reports zero findings. Local build/probe/DB artifacts are ignored and excluded. README now accurately says pre-release, Sprint 16A/16B in progress, unsigned local package, and no GitHub Release.

Fixture/test changes only: `test_ai_orchestrator.py` 14/14 and `test_codex_adapter.py` 6/6. Initial targeted run failures due stale constructor/expected usage schema were fixed and documented in progress.

Next: final staged review, commit/push `main`, verify remote SHA/Private visibility, then run `.github/workflows/windows-unsigned-build.yml` on GitHub. Do not create a Release. SmartScreen/MOTW still needs a safe isolated VM. Sprint 16A/16B remain IN_PROGRESS; Sprint 17 BLOCKED.

## Hosted CI correction checkpoint - 2026-11-17

Initial hosted run 44107414091 failed at `Set up Python` with “3.12.14 ... not found for Windows 2025.” Checkout and Node setup passed; no build/test/artifact step executed. Official runner manifest lists stable Windows x64 3.12.10, so `.github/workflows/windows-unsigned-build.yml` now pins 3.12.10. Commit/push the focused correction and watch the new Actions run. Do not count run 1 as acceptance.
## Hosted CI Windows path-test correction - 2026-11-17

Run 44107926309 passed Windows toolchain setup and dependency install, then failed 2/120 backend tests. The failures compared `WorkspaceBoundary.resolve()` canonical output to the input temporary path's short alias; production containment still rejected traversal/symlink escapes. Updated only test expectations to use `boundary.root`; local security suite 11/11 passed. Commit/push this test-only correction and verify the next hosted run.
## HANDOFF - Hosted CI manifest failure (2026-11-17)

Current repo: `https://github.com/serhankoral/kardo` is Private; `main` at `915b7e8bf4ba74e471abb98e9a9c75d500094dc8` matches origin before the current uncommitted manifest fix. User has authorized focused CI commits/pushes. Preserve history; no force-push or stable Release.

Run 44108834610 passed 120 backend tests, frozen backend smoke, frontend build, Rust check, NSIS build, and installer unsigned/hash recording. It failed at `Write source and artifact manifest` because `powershell.exe` invocation returned 1; artifact upload skipped. Exact PowerShell stderr was captured by Python and not surfaced, so do not claim a more specific root cause. Local validation with existing artifacts succeeded after moving signature collection into the workflow's pwsh step; the manifest now consumes a strict three-key JSON status record and fails closed.

Next: review staged diff and secret scan; run workflow-specific static validation if the tool is available, commit/push only the focused fix, watch next Actions run, download the artifact to temp and compare installer SHA-256/size with its manifest and exact source SHA. Do not rebuild locally or create a Release. Sprint 16A remains IN_PROGRESS: hosted artifact proof pending and SmartScreen/MOTW UNKNOWN without isolated Win11 VM. Sprint 16B remains IN_PROGRESS; preserve its prior PASS evidence and UNKNOWN actual billing/generic semantics. Sprint 17 BLOCKED.

## Run 44112905907 artifact verification and source caveat - 2026-11-17

The hosted workflow succeeded on `18a41c51f5b2146da0d3586a354eb8c897936edb`. Downloaded artifact matched its manifest: installer 19,768,582 bytes, SHA-256 `0e2fef3cfd0a2d87f6be7c3d5765d3667ebc31a070bdb9eda8bcc363c141a04e`, `NotSigned`; manifest git_head matched the run and remote main. However `worktree_dirty=true` and the manifest's working-tree digest differed from the clean checkout, so exact clean source mapping remains UNKNOWN.

The follow-up hashes tracked Git blobs at HEAD and records worktree status paths. Local manifest generation passed. Commit/push this focused integrity correction and inspect the next hosted manifest's dirty path list and source digest. Keep 16A open until the source caveat is resolved; SmartScreen/MOTW remains UNKNOWN. 16B evidence is unchanged and remains IN_PROGRESS; 17 remains BLOCKED.

## Hosted CI run 5 acceptance evidence - 2026-11-17

Run 44117365174 succeeded on `ceb9da5ee74409496439b9786f5132ee6ab282fb`. Its downloaded artifact was independently checked: installer 19,771,386 bytes, SHA-256 `a3f7898703dc68111c715f65ef888699415882dcc732a41ee48fee49a4c31753`, exactly matching manifest; Authenticode `NotSigned`. Manifest source HEAD and Git-blob source digest matched local commit (`3987ed16fd4d12ab75b59e4251b0b16fdef3595e1975d35d563d49c4dfd86b02`, 93 files). Tauri changed only the two generated schema files listed in manifest `worktree_status`; the source fingerprint uses committed Git blobs. Local Tauri NSIS build exited 0 without tracked changes.

16A hosted CI and source/artifact integrity are PASS. SmartScreen/MOTW remains UNKNOWN pending isolated Windows 11 browser download. Keep Sprint 16A open until that criterion is evidenced. Sprint 16B remains open with actual provider billing and unasserted generic semantics still UNKNOWN. Sprint 17 remains BLOCKED.

## Latest Sprint 16A/16B and hook checkpoint - 2026-11-17

- Hook failure is still present only in the long-lived PID 4008 log: latest relevant SQLite row is 15:58:11 UTC, `after_agent/legacy_notify`. The global `notify` key is absent. PID 4008 is the active parent hosting this current work (child command-runner/node-repl/PowerShell processes observed), so do not terminate it. New isolated CLI test at 16:07:25 UTC returned `READY`, exit 0, no hook error; new log query found zero hook-runtime warnings. Restart the Codex host normally to clear stale in-memory configuration. Legacy computer-use turn-ended notifications are disabled while `notify` is absent; hooks.json and other hooks remain unchanged.
- Windows 11 Pro host has virtualization/VMMS, but user is not admin; Hyper-V `Get-VM` returns Access Denied; DISM Sandbox query requires elevation; Sandbox executable absent; WSL Docker distribution is not a Windows guest. No browser MOTW test or security setting change. Sprint 16A BLOCKED pending access to a disposable Windows 11 VM/Sandbox and real browser-downloaded artifact test.
- Sprint 16B acceptance review: required execution/cancellation/process/result/usage-provenance/GUI/migration/test rows PASS. Exact provider bill is UNKNOWN by design and not required when the provider reports `free_or_unpriced`; arbitrary semantic correctness without a declared expected result is outside required acceptance. Mark Sprint 16B COMPLETED while keeping those product data/verification limits explicit.
- Sprint 17 stays BLOCKED until 16A passes. No Release created.

## Handoff - Sandbox launched; private artifact authentication required - 2026-11-17

Current Sandbox is alive and Edge is open on GitHub sign-in. Current user did not enter or expose credentials. The private Actions URL returned 404 before authentication. Real guest confirmed through `WindowsSandboxRemoteSession`, `vmmemWindowsSandbox`, VM worker, and the visible Sandbox desktop; no admin/elevation or security-policy changes were used.

Artifact run 44117365174 is available per GitHub artifact API; prior manifest SHA `a3f7898703dc68111c715f65ef888699415882dcc732a41ee48fee49a4c31753`, 19,771,386 bytes. This does not count as a Sandbox download/hash. No Zone.Identifier or SmartScreen outcome exists. Screenshot: `docs/evidence/sprint-16a/sandbox-private-run-44117365174-unauthenticated.jpg`.

Next: user needs to authenticate in the visible Sandbox Edge session, then say it is ready. Continue only after login is complete: download from run artifact in Edge, verify file SHA, inspect Zone.Identifier, and observe default SmartScreen/AppControl with no bypass. Keep Sprint 16A BLOCKED and Sprint 17 BLOCKED until the result is recorded.

## Handoff - Sprint 16A closed; Sprint 17 started - 2026-11-17

The preceding unauthenticated-browser entry is historical and superseded. The user signed in to GitHub inside Windows Sandbox Edge. Because Computer Use could not capture the guest, the supported `wsb` CLI was used to run read-only checks and capture actual guest screenshots through a narrowly shared evidence directory. The guest was Windows 11 Enterprise build 26100, user `WDAGUtilityAccount`.

Run 44117365174 artifact was downloaded by Edge from the run's artifact link. ZIP SHA-256 `4C35B3208F6D4C64F09E901EAE8F63731E06EFC9FEAD75271616C7B68330B002`, size 19,759,642, ZoneId=3. Windows Shell extraction yielded `Kardo-Setup-x64.exe`, SHA-256 `A3F7898703DC68111C715F65EF888699415882DCC732A41EE48FEE49A4C31753`, size 19,771,386, ZoneId=3, `NotSigned`. The manifest hash matched.

Normal Shell open produced no warning or block; NSIS ran and Kardo plus backend started. Smart App Control was Evaluation (`VerifiedAndReputablePolicyState=2`), not Enforcement. SmartScreen policy was unconfigured; Microsoft documents its default as enabled, but the guest's Windows Security UI setting could not be opened. Therefore the observation is “no warning in this guest,” not a guarantee for other devices or SAC Enforcement. No security settings changed and no warning bypassed. Installer was not run on the host. App was closed normally, no Kardo/backend process remained; cleanup exit code was unavailable.

Evidence directory: `docs/evidence/sprint-16a/sandbox-wsb-cli-20261117/`. Sprint 16A **COMPLETED**, Sprint 16B remains **COMPLETED**, Sprint 17 **IN_PROGRESS**. Next: continue the existing Sprint 17 plan—sidecar/integrity, clean install/upgrade/repair/uninstall, rollback, data retention, and default-security acceptance. Do not claim those Sprint 17 criteria are complete yet. No commit/push; the final batch policy remains.

## Handoff - Sprint 17 installer and sidecar verification - 2026-11-17

Sprint 16A closure evidence and Sprint 16B completion were retained. Sprint 17 remains **IN_PROGRESS**; Sprint 18 has not started.

Code changes: `apps/desktop/src-tauri/build.rs` hashes the frozen release backend and embeds the expected SHA-256; `src/lib.rs` verifies the packaged sidecar before spawn and writes token-free startup errors to `%APPDATA%\app.kardo.desktop\backend-startup-error.txt`; exact `sha2 = 0.10.9` was added as a direct pinned dependency. Targeted tamper test, release `cargo check --locked`, and embedded-hash test passed. rustfmt was unavailable.

Windows Sandbox evidence is under `docs/evidence/sprint-17/sandbox-existing-20261117/`. Test-only 0.1.0 -> 0.1.1 upgrade retained the database hash and marker; rollback restored 0.1.0 and retained both; uninstall removed app binaries and retained user data. These tests reused an existing profile, so clean-install is UNKNOWN. Repair is UNKNOWN. Uninstall exit codes were not captured. A process audit observed the GUI and two backend processes; a graceful GUI close left no matching process. Backend exit codes remain UNKNOWN. Some individual launch samples did not show a backend, so investigate only if a new targeted run can capture process start and exit status atomically. The direct stdin shutdown diagnostic raced server startup and failed; do not repeat it unchanged.

Remaining Sprint 17 gates: clean-profile install, repair, backend exit-code/health evidence for the installed packaged build, MOTW/default security behavior for the current package, and SBOM/license inventory. No test package should be published. The test build outputs were restored from pre-build copies with verified hashes; `dist/Kardo-Setup-x64.exe` was unchanged. No commit/push was made.

Repair follow-up: `repair-test.txt` confirms NSIS `/UPDATE` restored the temporarily isolated packaged sidecar to SHA-256 `1e05741bd2fbd67042302ad271369155b70b43d15bc01e24976f7c588db5316f`; SQLite SHA-256 and retention marker were unchanged. The installer process exit code was not captured. Repair outcome is PASS. Remaining UNKNOWN: clean-profile installation, current-package MOTW/default-security test, and backend exit code. Do not advance to Sprint 18.

## Current authoritative Sprint 17 handoff - 2026-11-17

Sprint 16A and Sprint 16B are COMPLETED. Sprint 17 is IN_PROGRESS; Sprint 18 has not started. The prior S17 notes saying clean-profile/backend exit/SBOM were UNKNOWN are superseded where the current test provides newer evidence; prior failure records remain preserved.

Latest clean Sandbox test: `docs/evidence/sprint-17/sandbox-clean-20261117/final-clean-lifecycle.txt`. New Sandbox ID `3c9f2f22-5b49-4f32-957f-4ec35f7bb731`, Windows 11 Enterprise build 26100, clean WDAGUtilityAccount profile. Test-only installer `Kardo-test-0.1.1-jsonl.exe`, SHA-256 `F844CCF38C2325BF081D7233DF3B764997736A4D9DA674FA03A8F8554E184E42`, 19,238,742 bytes, NotSigned; source commit `c273ed9cb07ea0fb52e17f511ce3f3c87f59f742`, dirty worktree fingerprint `0dde50a007954eecae6148d46615b3a1555a825b7d1323f2014bb5cfb2a04c3b`. Install exit 0; GUI and backend process tree observed; first-run DB created; normal close accepted; application-owned backend JSONL records PID 7280, shutdown stdin true, exit code 0, forced false; no Kardo processes remained. GUI screenshot: `final-clean-first-run-gui.png`.

`backend-lifecycle.jsonl` writer was changed to compact single-line `serde_json::to_string`; its targeted unit test passed. The new real Sandbox run now verifies the managed child exit status, superseding the external observer's null exit-code result. The earlier malformed multiline JSON failure remains in `lifecycle-package-run.txt`.

SBOMs now include npm, Cargo, Python runtime/build locks, and a two-component bundled runtime inventory. `python scripts/generate_sbom.py` passed; the reproducibility rerun yielded identical SHA-256s for five CycloneDX BOMs, environment BOM, and notices. Unknown license metadata count is zero; full license text bundle/legal review is not asserted. `cargo fmt --check` was run with pinned Rust 1.99.1 rustfmt and failed due pre-existing formatting hunks in `src/lib.rs`; build.rs targeted check passed.

Remaining release gate: current 0.1.1 test package has not been downloaded by Edge over HTTPS, and its Zone.Identifier/SmartScreen/SAC behavior is UNKNOWN. It was copied through the Sandbox shared folder. Do not reuse the 16A package security evidence. A private authenticated HTTPS artifact path and browser download are prerequisites. No security controls were changed or bypassed.

No commit/push/release was made; the user's current instruction defers batch commit/push until all Sprint 17 mandatory acceptance criteria pass. `dist/Kardo-Setup-x64.exe` stays at hash `FA56C1541A106EFC868889C81D62C1A62064D9BA6FAD232F3CC850400D556A57`; overwritten build targets were restored from verified `.tools/sprint17-precompact-jsonl-build-backup/`. Do not begin Sprint 18.

## Handoff - Sprint 17 temporary private artifact ready - 2026-11-17

Sprint 17 remains IN_PROGRESS. Sprint 16A and 16B remain COMPLETED; Sprint 18 NOT STARTED.

The hash-identical test installer is available in private Actions artifact run `44171085929`, artifact name `kardo-sprint17-test-installer-c273ed9`, URL: `https://github.com/serhankoral/kardo/actions/runs/44171085929`. Temporary branch `codex/sprint17-private-edge-test` commit `757aacaaf9741c93d4bee3c6265bebcb585ec892` is based on source HEAD `c273ed9`; only the candidate EXE, hash/source manifest, and upload workflow were pushed. `main` remains unchanged; no release was created. Host-side artifact download matched 19,238,742 bytes and SHA-256 `F844CCF38C2325BF081D7233DF3B764997736A4D9DA674FA03A8F8554E184E42`.

The new Sandbox Edge opened the private Actions run and displayed signed-out 404. Screenshot: `docs/evidence/sprint-17/sandbox-clean-20261117/sandbox-edge-artifact.png`. Required user action: sign in to GitHub in that Edge session, then tell Codex “hazır”. Do not use host `gh` download as the browser test. After authentication: download the Actions artifact in Edge, record ZIP/EXE hashes and `Zone.Identifier`, then observe SmartScreen/SAC and launch normally with no warning bypass. The candidate is `NotSigned`; the prior Sprint 16A package's result is not evidence for this test.

`cargo fmt --check` now PASS after formatting only `src/lib.rs` and `build.rs`; no behavior changes or installer rebuild. SBOM generation and reproducibility remain PASS; full-text license legal review is not asserted. The clean-install/backend shutdown evidence remains PASS from `final-clean-lifecycle.txt`. No production release, main commit/push, or `dist` change.
## Handoff - Sprint 17 closed; Sprint 18 acceptance underway - 2026-11-18

Sprint 17 is COMPLETED; Sprint 16A/16B remain COMPLETED. Sprint 18 is IN_PROGRESS and owns final clean Windows release-readiness acceptance. Do not create a stable release until its evidence matrix is complete.

The last Sprint 17 gate used the authenticated Windows Sandbox Edge session and Private Actions run `44171085929`, artifact `14368296216`. ZIP SHA-256 `B03012D09D1ADD7D02E613306A22947FD75E5C1269CCAE8A5BF96FFABE59B6BA`, size 19,238,908, ZoneId=3. Extracted unsigned test EXE SHA-256 `F844CCF38C2325BF081D7233DF3B764997736A4D9DA674FA03A8F8554E184E42`, size 19,238,742, ZoneId=3; matches the already clean-install-tested candidate from source HEAD `c273ed9cb07ea0fb52e17f511ce3f3c87f59f742`.

Sandbox security state: SAC Evaluation (`VerifiedAndReputablePolicyState=2`), not Enforcement. Launch produced the generic Windows Shell unsigned-publisher warning. No SmartScreen-specific branded verdict was observed; registry values were unconfigured, Debug channel disabled. The warning was canceled; Run was not clicked. No installer launch is claimed from this security observation, and no controls were changed or bypassed. Evidence lives in `docs/evidence/sprint-17/sandbox-clean-20261117/`; signed SAS HostUrl is redacted in the log.

Sprint 18 task is to close online/offline install, first-run, user OAuth + real provider, task/resume, memory, upgrade, and uninstall/data-preservation evidence on clean Windows. Existing clean first-run GUI/backend and historical upgrade/rollback/repair/uninstall test evidence are reusable only within their recorded scope; do not claim configured-provider, OAuth, or end-to-end task/resume acceptance without a real user-authorized account and observed run. User-provided credentials are not in hand and must not be requested or logged by automation. No stable release yet.

Git: Private repo `serhankoral/kardo`; latest `main` commit `d946b9954e2940ab065365db31089319b0b836c9` is pushed and matches remote. Repository visibility remains PRIVATE. The authorized temporary artifact branch is `codex/sprint17-private-edge-test` at `757aacaaf9741c93d4bee3c6265bebcb585ec892`; successful private artifact workflow run `44171085929`. Additional raw Sandbox scripts and test EXEs remain untracked locally and were intentionally excluded from the source commit; they were not deleted. Continue Sprint 18 without publishing a release.

Latest main Hosted CI run `44178302166` succeeded. Its uploaded unsigned installer artifact `14371807608` was downloaded to ignored `.tools/sprint18-run44178302166-artifact/` and matched its manifest: 19,785,632 bytes, SHA-256 `C8FDB9450B73F0C6118056275F2CFB590D06AC60FC01581941A24842453A2955`, NotSigned. Source HEAD is `d946b9954e2940ab065365db31089319b0b836c9`; manifest Git-blob digest `77574e08c36bbb861b934450129a70c722a84adc51ea53c6d7491c1778c803bb`. This is not a final release. Sandbox Edge could not be controlled through the accessibility surface, and a `wsb exec` request to launch the browser was rejected by command policy; current artifact MOTW/SAC/install status remains UNKNOWN. No attempt to bypass the policy was made.

Sanitized run manifest and verifier record are committed under `docs/evidence/sprint-18/`; the installer EXE remains in ignored `.tools`, not source control.

## Handoff - Sprint 18 current artifact verified; install held - 2026-11-18

Real Sandbox Edge evidence for current Private Actions run `44178302166` is available. ZIP `70AEB9CC0830941C182FCEA8E12CC4717710B4EA794416BCB04E6B5B87CEA3E9` (19,773,889 bytes) and extracted EXE `C8FDB9450B73F0C6118056275F2CFB590D06AC60FC01581941A24842453A2955` (19,785,632 bytes) both have ZoneId=3. EXE signature is NotSigned and CI manifest identity matches. Screenshot `docs/evidence/sprint-18/sandbox-run-44178302166/guest-current-desktop.png` SHA-256 `9F8E5B486F9ED130E8B2C214DC46B277BC0F17F22E945F9D31CA34F3418AC4D1` shows the guest Edge run and Downloads panel. User reported download completed without warning.

Guest SAC is Evaluation (`VerifiedAndReputablePolicyState=2`); SmartScreen policy registry values were unset and no installer verdict is known. The Sandbox already has Kardo 0.1.1 plus a database under `%APPDATA%\app.kardo.desktop`; run 44178302166 package is 0.1.0. Do not install/downgrade in this state without explicit approval; no app data was changed. A second Sandbox could not start (`CO_E_APPSINGLEUSE`). Next: use a safe fresh guest for current package installation, GUI/backend shutdown and data-retention checks. OAuth/live provider tests require user-configured credentials and must not consume paid quota absent approval. Task/resume and installed memory checks remain open. Keep Sprint 18 IN_PROGRESS; no release.

## Handoff - Sprint 18 clean Sandbox ready for Edge download - 2026-11-18

User authorized closing the prior Sandbox after verifying its evidence on the host. Old guest `3c9f2f22-5b49-4f32-957f-4ec35f7bb731` was stopped; host evidence remains under `docs/evidence/sprint-18/sandbox-run-44178302166/`. New guest `7e3ac488-faf5-43d9-8dce-87051cf064b2` is Windows 11 Enterprise build 26100 and has no Kardo install/data paths, uninstall registration, or process (`clean-initial-state.txt`, PASS).

CUA-selected Sandbox surfaces and the separate `wsb connect` window show host terminal UI instead of guest desktop. Do not repeat those interaction methods. Manual step needed: in the visible new Sandbox, open Edge, sign into GitHub if required, open `https://github.com/serhankoral/kardo/actions/runs/44178302166`, and download artifact `14371807608`. If any browser security warning appears, stop and report it; do not bypass. Then tell Codex the download is complete. Afterward verify ZIP/EXE hashes, ZoneId=3, and `NotSigned`; only then obtain action-time confirmation immediately before running the unsigned installer. Never use the old 0.1.1 guest or host downloads to claim clean-current-package acceptance.

OAuth/real provider request requires user-owned connection credentials and must avoid paid usage without approval. Installed task/resume, memory persistence, and install/GUI/backend/data-retention remain open. Sprint 18 stays IN_PROGRESS; no release.
## Sprint 18 handoff - OmniRoute configuration gap - 2026-11-18

- New clean Sandbox `7e3ac488-faf5-43d9-8dce-87051cf064b2` has no OmniRoute install/runtime (`docs/evidence/sprint-18/sandbox-run-44178302166/omniroute-state.txt`). Host OmniRoute 3.8.53 and KARDO's loopback health adapter are healthy, but this is not proof of packaged/clean-Sandbox integration; no provider or inference request was made.
- KARDO Settings currently stores an OmniRoute inference key only, protected by Windows DPAPI. It does not manage upstream provider API keys/accounts or OmniRoute OAuth and does not automatically transfer provider credentials. Gemini Notebook OAuth is a distinct connector.
- Existing safe configuration: add provider in OmniRoute dashboard using provider-specific API key/OAuth; create OmniRoute inference key; enter that key in KARDO Settings → Providers → OmniRoute API credential; Check service / Load models. Never enter the upstream key or management token in that field.
- Sprint 18 gap remains: build a separate management credential/settings/API flow, verify against installed OmniRoute 3.8.53, and later have the user perform provider/OAuth setup through KARDO's secure UI. No secret was used or requested in chat. Keep Sprint 18 IN_PROGRESS; do not advance/release.

## Sprint 18 handoff - provider management implementation; live credentials still pending - 2026-11-18

The preceding OmniRoute gap handoff is historical and superseded for API-key provider management. The current local worktree contains a DPAPI-separated management credential path, authenticated provider CRUD/test/models/adoption API, migration 0014, and Settings UI for OpenAI API, Google AI Studio, Vertex, NVIDIA, OpenRouter and Ollama. Fixture tests/build checks pass; actual credentials and mutations were not used. See `tasks/SPRINT-18.md` and `docs/omniroute-integration.md`.

Current safe facts: host OmniRoute 3.8.53 health is HTTP 200/healthy; unauthenticated provider listing is HTTP 401. Clean Sandbox has no OmniRoute runtime. The UI currently needs an admin-scoped OmniRoute Access Token, provisioned once through OmniRoute Settings → Access Tokens, and a separately entered upstream provider key. Inference needs the separate existing OmniRoute inference credential. Before sending actual provider keys, verify at-rest secret encryption on the specific OmniRoute service; prior host diagnostics recorded a storage-encryption warning. No secrets should be pasted in chat or terminal.

Remaining blockers: Kardo does not provision/start/stop an owned OmniRoute service on clean Windows; provider-specific OAuth is not implemented; the one-time OmniRoute-panel token step remains; no real user provider connection/inference has been tested; installed task/resume, memory and other Sprint 18 clean-install acceptance remains open. Sprint 18 IN_PROGRESS; Sprint 19 NOT STARTED. No commit/push/release. Ask the user to enter the required credentials only inside KARDO Settings after storage encryption has been verified, then run a brief user-approved provider test/inference.

## Sprint 18 handoff - provider management implementation; live credentials still pending - 2026-11-18

The preceding OmniRoute gap handoff is historical and superseded for API-key provider management. The current local worktree contains a DPAPI-separated management credential path, authenticated provider CRUD/test/models/adoption API, migration 0014, and Settings UI for OpenAI API, Google AI Studio, Vertex, NVIDIA, OpenRouter and Ollama. Fixture tests/build checks pass; actual credentials and mutations were not used. See `tasks/SPRINT-18.md` and `docs/omniroute-integration.md`.

Current safe facts: host OmniRoute 3.8.53 health is HTTP 200/healthy; unauthenticated provider listing is HTTP 401. Clean Sandbox has no OmniRoute runtime. The UI currently needs an admin-scoped OmniRoute Access Token, provisioned once through OmniRoute Settings → Access Tokens, and a separately entered upstream provider key. Inference needs the separate existing OmniRoute inference credential. Before sending actual provider keys, verify at-rest secret encryption on the specific OmniRoute service; prior host diagnostics recorded a storage-encryption warning. No secrets should be pasted in chat or terminal.

Remaining blockers: Kardo does not provision/start/stop an owned OmniRoute service on clean Windows; provider-specific OAuth is not implemented; the one-time OmniRoute-panel token step remains; no real user provider connection/inference has been tested; installed task/resume, memory and other Sprint 18 clean-install acceptance remains open. Sprint 18 IN_PROGRESS; Sprint 19 NOT STARTED. No commit/push/release. Ask the user to enter the required credentials only inside KARDO Settings after storage encryption has been verified, then run a brief user-approved provider test/inference.

## Sprint 18 checkpoint - Hosted CI passed; external provider secret security blocks live test - 2026-11-18

Private `main` commit `50459db247cca5609addd8bd943ae198e7d871ad` passed Hosted Windows run `44320967017`. Artifact `Kardo-Setup-x64.exe` is 19,798,357 bytes, SHA-256 `51b20eae489c9f6cf66397e35cf9e3764827ab87d220bbf2750e103143eccd45`, NotSigned, matched to its CI manifest; details in `docs/evidence/sprint-18/run-44320967017/`. This build artifact has not been installed and is not released.

The real host's read-only OmniRoute Doctor check exited 1 and reported the `STORAGE_ENCRYPTION_KEY` warning. No key value or warning payload was displayed. Do not enter upstream API keys in KARDO until the OmniRoute service's at-rest encryption is configured and any existing credentials are safely handled. The clean Sandbox also has no OmniRoute runtime. Provider-specific OAuth and live account/inference tests are not done.

Next user-only step for a live provider test: configure/confirm OmniRoute storage encryption through its supported deployment method, then add an `admin`-scoped management access token through OmniRoute Settings → Access Tokens and enter it only in KARDO Settings. Add the provider API key only after encryption is confirmed. The separate OmniRoute inference key is required for Kardo's inference/catalog route. Never send secrets in chat or terminal. Sprint 18 remains IN_PROGRESS; Sprint 19 NOT STARTED.

## Sprint 18 OmniRoute current user action gate - 2026-11-18

Latest acceptance assessment is in `tasks/SPRINT-18.md`. API-key provider management is implemented for the six UI entries and hosted build passed, but no real credentials were used. Do not request a provider key yet: the target host OmniRoute Doctor reported `STORAGE_ENCRYPTION_KEY`. First have the user verify/configure encryption and safely handle any existing stored credentials. Then the user may enter an `admin`-scope management token and provider key only in KARDO Settings; the one-time admin-token panel step and provider-specific OAuth remain gaps. No credential should be sent through chat or terminal. Live provider inference remains blocked pending user-controlled credential entry and an explicitly quota-safe request. Keep Sprint 18 IN_PROGRESS and Sprint 19 NOT STARTED.
