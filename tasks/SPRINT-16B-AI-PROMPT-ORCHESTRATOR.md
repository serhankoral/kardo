# Sprint 16B - AI Prompt Orchestrator

- **Status:** COMPLETED (2026-11-17 closure review; required acceptance matrix is PASS with honest UNKNOWN provider billing recorded as data, not as a fabricated price). Sprint 17 remains BLOCKED by Sprint 16A.
- **Goal:** Compose Kardo's existing Planner and Consultant roles into a secure, budgeted workflow that prepares prompts, submits execution through Codex app-server, and reports evidence-based outcomes.
- **Dependencies:** Sprints 04, 05, 06, 07, 08, 10, 14, and 16; ADR-0005 and `docs/ai-prompt-orchestrator.md`.
- **Scheduling:** Planned after Sprint 16 foundation/integration validation and before release delivery work in Sprint 17–18. This addition does not modify Sprint 01 or the scope of its prerequisite sprints. Sprint 16A's Windows build runner is a separate infrastructure dependency and must not be assumed available.
- **Work:** Orchestrator state machine; Planner brief and Consultant advisory reuse; supported provider selection including optional OpenAI API and configured local/Codex-only paths; Codex app-server prompt submission; bounded memory context/provenance; prompt revision/fingerprint deduplication; evidence-based success/failure/incomplete assessment; task/agent/provider budgets; approval gates; timeout/cancellation/iteration limits; redacted run/usage/cost history; versioned persistence migration and retention controls.
- **Files:** Backend orchestration services and contracts; persistence migration; provider/router and Codex adapter integration; desktop task/advisor views; tests; `docs/ai-prompt-orchestrator.md`, `docs/security.md`, `docs/token-policy.md`, and `docs/progress.md` evidence.
- **Tests:** Deterministic route and verified capability choice; Planner/Consultant role reuse; Codex app-server protocol prompt/turn; supported API advisory path and credential-absent path; local-only routing and no silent fallback; scoped memory/provenance; unchanged-prompt deduplication; budget and price/usage provenance; actual versus estimated cost labeling; structured success/failure/incomplete assessment; critical approval and denial; timeout/cancel; bounded review/retry cycles; redaction/no-secret persistence; idempotent run transitions and migration upgrade.
- **Acceptance:** User tasks can be analyzed and turned into validated prompts; eligible prompts are sent through the existing Codex app-server adapter; Consultant advice uses only a configured supported provider; absent API access has an explicit Codex/local path or recoverable blocked result; memory is bounded, scoped, and traceable; repeated prompts and unbounded loops are prevented; critical actions remain approval-controlled; results and usage history are auditable without secrets; all criteria have reproducible test evidence.
- **Rollback:** Disable the orchestration entrypoint and provider advisory routes; keep task and audit records readable; do not delete memory, task history, credentials, or user data; downgrade only through a migration path that preserves run history.

## Implementation checkpoint (2026-11-16)

### Completed and verified in this checkpoint

- Workspace paths are resolved and checked before an orchestration run or token reservation is persisted.
- Planner and Consultant use their existing structured, read-only Codex App Server roles. Planner output is schema-validated and redacted before persistence; Consultant findings are bounded, schema-validated, redacted, scoped to the same task, and deduplicated.
- Prompt run input/output usage is recorded as estimated and reconciled through the existing token accounting service. No price or provider-reported usage is invented.
- A user action can approve the exact validated plan digest through a single-use ADMIN grant. Plan approval leaves the task queued and does not execute code.
- Desktop Tasks UI exposes workspace selection, Planner analysis, Consultant review, plan review, plan approval, and an explicit Codex sign-in action. OAuth stays in Kardo's isolated Codex home; the app requires `cli_auth_credentials_store = "keyring"` and refuses conflicting settings rather than falling back to file credentials.
- Missing Codex sign-in returns a durable recoverable `codex_login_required` run state before starting a model turn. App Server auth status does not return credential material.
- Fixture integration proves the Planner/Consultant protocol, review deduplication, exact plan approval, queued task state, invalid workspace rejection before persistence, sign-in lifecycle, and secret-free run records.

### Verification results

- Backend full suite: **100 passed, 0 failed** with project Python 3.12. A preceding run had 8 failures because `test_token_accounting.py` still expected migration 11; that fixture expectation was updated to 12, and the complete suite then passed.
- Desktop `npm run build`: **PASS** (TypeScript and Vite 7.3.8 production build).
- Tauri `cargo check --locked`: **PASS**.
- `git diff --check` on changed implementation files: **PASS** (only Git line-ending normalization notices).
- Installed Codex CLI/App Server: **0.167.2**. A temporary-home `initialize` + `account/read` probe passed with `requiresOpenaiAuth=true`, `account=null`; no model call or browser login was performed. This confirms the current isolated home is signed out.

### Continuation checkpoint (2026-11-16)

- Implemented a leased Executor turn through the existing Codex App Server adapter. App Server permission requests remain fail-closed; workspace writes and network-disabled turn policy are preserved.
- Added explicit execute/cancel endpoints and Tauri commands. Task execution receives a one-use authorization bound to task request digest, approved plan digest, and canonical workspace. Running task state is polled in the desktop UI; cancellation reaches `turn/interrupt`.
- Fixture App Server lifecycle tests now cover successful completion, failed turn, cancellation, timeout/incomplete, output secret redaction, provider-reported token usage, task/run state persistence across backend restart, and HTTP cancellation. The tests exercise the adapter with a protocol fixture, not live inference.
- Token counts from the App Server event are preserved as numeric values in redacted outcome records. Estimated prompt/budget values remain separately labeled. Unknown model and cost remain `UNKNOWN`; successful turn status does not claim content validation (`task_result_validation=UNKNOWN`).
- Real desktop inspection found that the backend child environment had removed `APPDATA` and `USERPROFILE`, preventing safe Codex CLI discovery and isolated-home validation. Both paths were added to the existing narrow environment allowlist. A sanitized-environment App Server status check then returned `signed_out`, proving discovery and isolation check work without copying global auth.
- Real GUI smoke: Tauri window opened, backend showed `Connected · database schema 12`, and configured OmniRoute reported healthy. A GUI task was created and remained queued. Codex status was `signed_out`. The task form has no per-task model-group selector. No model call, plan execution, project mutation, or real task cancellation was performed in the GUI.
- No OmniRoute chat completion or provider-usage reconciliation is wired to this task workflow. OmniRoute health/model catalog availability is not inference evidence. A model-group selector alone would not truthfully satisfy routing; this remains open. No provider inference was triggered because account pricing/quota was not verified and the repository rule forbids enabling paid service use without the required approval.

### Verification results

- `apps/backend/.venv/Scripts/python.exe -m unittest discover -s tests -v` — **101 passed, 0 failed**. This run includes the implementation, API cancellation, and token-redaction tests. The focused API integration test was rerun after adding backend-restart persistence assertions and passed.
- Focused tests: `test_executor_lifecycle_cancellation_timeout_and_secret_redaction` — **PASS**; `test_analyze_uses_app_server_fixture_and_stops_at_plan_approval` — **PASS** after its restart persistence assertion; security structured redaction test — **PASS**.
- `npm run build` — **PASS**. `cargo check --locked` — **PASS**, including the final Windows child-environment allowlist change.
- Real GUI runtime — **PARTIAL**: window opened and local backend connected, but Codex is signed out. OmniRoute GUI health showed healthy; no OmniRoute inference was run.
- Initial system Python test failed with missing `httpx`; used the project `.venv` for the passing run. The fixture API test initially returned `codex_login_required` until its test-only Codex home was isolated correctly; it then passed. An initial GUI attempt exposed a missing-home environment failure; the narrow `APPDATA`/`USERPROFILE` fix passed the sanitized-environment check and GUI now reports `signed_out` rather than an API error.

### Acceptance blockers; Sprint 16B remains open

- Live authenticated Codex App Server execution, real GUI progress/result/cancel lifecycle, and real backend/subprocess shutdown evidence remain **UNKNOWN** because the isolated Codex home is signed out.
- Per-task model-group selection and actual OmniRoute model/provider usage reconciliation remain **NOT IMPLEMENTED / UNKNOWN**. Fixture Codex token usage (42 input / 7 output) validates App Server reported-vs-estimated bookkeeping only; it is not OmniRoute usage.
- User-visible validation of task result content is **UNKNOWN**; executor turn success is recorded separately from result correctness.
- GUI task creation is proven. Group selection, executor run, GUI cancellation, and GUI shutdown are not proven.

Sprint 16B remains **IN_PROGRESS**. Do not start Sprint 17 or any dependent sprint until all mandatory criteria are PASS.

Sprint 16B remains **IN_PROGRESS**. Sprint 17 and all dependent delivery work remain gated.

## OmniRoute Consultant usage reconciliation (2026-11-16)
- Added an explicit per-review provider choice; the Codex App Server path stays the default. Selecting OmniRoute resolves the verified `kardo-consultant` profile then sends one idempotency-keyed completion request. Strict JSON schema checks prevent malformed advice from being accepted.
- Actual provider/model, request ID, route decision, token counts, and cost header are recorded separately from token estimates; missing telemetry is UNKNOWN and a zero cost is ambiguous `free_or_unpriced`. Actual reported tokens replace the Consultant's estimated ledger entry.
- Fixture evidence: provider/model/counters/cost survive in the run outcome and token ledger. Full backend 104/104; desktop build and locked Tauri check PASS. Live provider inference and complete GUI lifecycle are still unverified; Sprint 16B remains IN_PROGRESS.
## Acceptance matrix (2026-11-16)

| Requirement | State | Evidence / gap |
|---|---|---|
| Executor start, persisted state, success/failure, timeout, cancellation and restart state | PASS (fixture); UNKNOWN (live) | Backend App Server fixture tests cover lifecycle and persistence across backend restart. No authenticated real Codex turn has run. |
| Cancellation closes the active turn/process and is not reported as success | PASS (fixture); UNKNOWN (live process tree) | Fixture verifies `turn/interrupt` and non-success terminal state. No real GUI cancellation or child-process snapshot was produced. |
| Result evidence, deduplication and repeat-execution protection | PASS (automated); UNKNOWN (real result correctness) | Redacted run/result records and duplicate suppression are covered by tests. No live result was available for user-visible validation. |
| OmniRoute provider/model/usage reconciliation | PASS (fixture); UNKNOWN (live provider) | Fixture response metadata and reported token/cost values are persisted separately from estimates. Live inference and provider ledger reconciliation were not run. |
| GUI task create, selected group, execution, progress, result, cancel and shutdown | FAIL / UNKNOWN | Real GUI launched; backend schema 12 Connected and OmniRoute health `healthy`. One task is queued (`2b976181-8788-486f-ba1e-d17a93354454`). Codex is `signed_out`; there is no task-level model-group selector. No live turn/progress/result/cancel/shutdown evidence. |
| No unverified provider cost or estimates presented as actual | PASS (automated) | Missing values remain UNKNOWN; estimates and reported usage are separate. A reported zero cost is labeled `free_or_unpriced`. |
| Sprint 16B overall | IN_PROGRESS | Required live integrations and GUI lifecycle are not proven. Sprint 17 remains gated. |

### Latest live GUI observation

- The Codex connect action opened the official OpenAI sign-in flow in Chrome and reached a personal-workspace consent/continue screen. The authorization action was not submitted. No credential was entered and no account authorization was completed; the app therefore remains signed out.
- The GUI showed the local backend connected (schema 12) and OmniRoute healthy, but these are service-health checks, not inference or executor evidence.
- The Tasks UI still has no per-task model-group selector. A Consultant-only Codex/OmniRoute choice exists; it does not select the Executor's model group.
- No real OmniRoute completion was sent because provider billing/quota conditions are not verified. Do not infer provider use from the saved credential or model catalog.

## Live Codex executor verification (2026-11-16)

- Codex status subsequently showed `connected · chatgpt` in the running KARDO GUI. This is current-session status; it supersedes the earlier signed-out observation above.
- Real GUI planning and explicit plan approval succeeded for task `258d02aa-e3e9-444c-8f98-a8626bf7f737`, targeting only `E:\Kardo\.codex\sprint16b-executor-probe\executor_write_probe.txt`. Executor started and reached a terminal App Server turn. The isolated task workspace is under the project and ignored by Git.
- The live result is **FAIL**, despite the application persisting `tasks.status=completed`, orchestration `state=completed`, and prompt run `state=succeeded`: Codex reported that the command tool rejected the write as blocked by policy; it also said no file was created and verification was not run. Independent filesystem inspection confirmed the expected file does not exist. This exposed a false-success phrase not covered by the Executor refusal classifier.
- Added the exact live output form and equivalent policy-denial phrases to `is_executor_refusal`; focused classifier and Sprint 16 integration tests passed (2/2). The corrected classifier has not been exercised in a second live GUI turn. The existing SQLite record is historical evidence and was not edited.
- The live run's App Server usage event reported input/output token counts, but it was a Codex App Server turn, not an OmniRoute inference. Model and cost remain UNKNOWN; token ledger aggregate provenance remains estimated. No live OmniRoute request was sent.
- The previous live run blocked by App Server approval and the earlier `%TEMP%` workspace attempt blocked by execution policy remain failed attempts; they were not repeated unchanged. The current project-local attempt was a new discriminating run outside TEMP and still failed at command execution policy.

### Current acceptance matrix (2026-11-16)

| Criterion | State | Evidence / remaining gap |
|---|---|---|
| Executor lifecycle: start, status, terminal result, failure and timeout | PARTIAL / FAIL live | Fixture lifecycle tests pass. Real GUI task planned, approved and executed; command was policy-blocked. The persisted record was falsely successful before the classifier fix. No corrected live run. |
| Restart state consistency | PASS fixture; UNKNOWN live restart | Fixture persists state across backend restart. No restart was performed during this live task. |
| Cancellation is non-success and resources close | PASS fixture; UNKNOWN live | Fixture cancel/timeout tests pass. No live cancel; no process-tree snapshot. |
| Result verification and duplicate prevention | PASS automated; FAIL live verification | Duplicate suppression and result records have fixture coverage. Live expected file absent and independent verification never ran; detector is corrected but not yet live-proven. |
| OmniRoute provider/model/token usage reconciliation | PASS fixture; UNKNOWN live | Provider telemetry is fixture-tested. This run used Codex App Server, not OmniRoute; cost/model unknown. |
| GUI create, group choice, execute, progress, result, cancel, shutdown | FAIL / UNKNOWN | Real GUI planning, approval, running and terminal status observed. Per-task model-group selector absent (FAIL); task output contradicted persisted success (FAIL); live cancel, process tree and natural shutdown remain UNKNOWN. |
| Truthful actual-vs-estimated usage/cost | PASS fixture; UNKNOWN live reconciliation | Live Codex App Server token event is not OmniRoute usage; actual model/cost unknown, ledger aggregate estimated. |
| Sprint 16B | IN_PROGRESS | Mandatory live execution/result/cancel/provider/GUI criteria remain incomplete. Sprint 17 remains gated. |

- No further live run is justified until the execution-policy cause is resolved through a supported configuration. Do not weaken or bypass host/Windows/Codex security policy. Do not edit global Codex configuration or copy global credentials.
- Follow-up regression coverage drives the exact policy-denial output through `CodexPlannerRuntime.execute` and asserts `failed` / `executor_refused`, not only the classifier helper. Correctly named focused suite: **3 passed** (Executor lifecycle incl. denial, refusal classifier, Sprint 16 integration). One earlier test command used a nonexistent unittest class name and failed at test discovery; it was corrected and rerun successfully.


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


## Latest continuation ? 2026-11-16

- The per-task Planner group is now durable and idempotency-bound. The desktop passes it at creation, backend stores it in the task request, and analysis uses the saved group; conflicting reroutes fail closed. Legacy records default to Codex.
- Regression test covers saved OmniRoute profile selection, exact route/report metadata and usage reconciliation, duplicate suppression, and conflicting-group rejection. Backend suite: **106 passed, 0 failed**. Desktop production build and `cargo check --locked`: **PASS**.
- GUI checkpoint `820ca22c-b3ab-48c9-92cf-7da011e5e63d` reached `awaiting_approval` using Codex; DB run `b90d7750-881f-4d9b-b448-89e1536d574a` confirms `codex-app-server`. The selected `kardo-local` route had no compatible Ollama catalog model on the prior UI attempt; no inference was sent. Neither observation proves live OmniRoute usage.

### Updated acceptance status

| Criterion | State | Evidence / remaining gap |
|---|---|---|
| Executor start/progress/success/failure/timeout and restart consistency | PASS with limits | Prior real GUI success and persistence across restart; fixture covers failure/timeout; no live timeout run. |
| Cancellation is non-success and resources close | PASS | Prior GUI cancellation returned cancelled/interrupted and observed task PIDs absent; natural GUI close/reopen documented. |
| Verifiable result and duplicate/replay protection | PASS with limits | Prior independently hashed exact output; automated run/task dedup covers repeated calls. Generic validator remains UNKNOWN. |
| Provider/model/reported usage and cost reconciliation | UNKNOWN live; PASS fixture | Fixture persists OmniRoute route metadata/reported tokens/cost and separates estimates; no charge-safe live completion was sent. |
| Task model group persists and conflict is rejected | PASS automated; UNKNOWN live GUI | API regression and desktop/Tauri builds pass; new pathway not exercised in a fresh GUI after patch. |
| Real GUI create, selected group, executor, progress, result, cancel and shutdown | PARTIAL / UNKNOWN | Historical GUI Codex execution/cancel/shutdown evidence passes; current saved-group/OmniRoute path not re-run after patch. |
| Actual versus estimated usage/cost | PASS automated; UNKNOWN live OmniRoute | Missing provider values remain UNKNOWN and estimates are distinct. Live OmniRoute route not used. |
| Overall Sprint 16B | IN_PROGRESS | Live saved-group GUI/provider reconciliation remains unproven. Sprint 17 remains gated. |

- Exact latest checks: `.venv\Scripts\python.exe -m unittest discover -s tests -v` from `apps/backend` -> 106/106 PASS (one non-failing ResourceWarning); `npm run build` -> PASS; `cargo check --locked` -> PASS. The first attempted backend commands had an incorrect venv path and did not start; corrected path passed. No commit or push.


## Real GUI task-group persistence ? 2026-11-16

- Fresh rebuilt Windows GUI selected `OmniRoute / kardo-planner` and created task `3cba95c9-c6c2-44d9-a374-0e25e67ad074`. SQLite proves the task request persisted `model_group=kardo-planner`, status `queued`, with zero prompt runs. **GUI selection/persistence PASS**; no inference was triggered.
- GUI closed naturally; Tauri dev session exited 0; Kardo process and local Vite listener were absent afterward.
- Remaining: no live OmniRoute completion/usage-cost reconciliation; no single GUI task has yet traversed saved OmniRoute analysis and Codex Executor/cancellation. Sprint remains **IN_PROGRESS**.

## Latest continuation — 2026-11-16

- Real GUI group selection/persistence is now **PASS** for task `3cba95c9-c6c2-44d9-a374-0e25e67ad074`; the stored request contains `kardo-planner`, the task remained queued, and no inference was issued.
- Read-only OmniRoute catalog returned 708 entries, no Ollama model, cloud profiles set to `auto` combos, and no pricing metadata. Current `kardo-local` resolution fails with `no_discovered_model_matches_profile`. No live provider request was made; provider-reported usage and cost remain **UNKNOWN**.
- Added a no-budget failure-audit path so credential/catalog/profile/model resolution failures become durable `blocked` run records with a reason and route profile. It does not invoke completion or reserve tokens; retries are deduplicated. Successful routes retain existing behavior.
- Targeted backend orchestrator suite: **13 passed, 0 failed**. `git diff --check`: **PASS**, with line-ending normalization notices only.
- Current acceptance: GUI task-group persistence PASS; route failure record/no-charge behavior PASS by test fixture; historical Codex App Server executor success and cancellation/process cleanup PASS by prior live evidence. Live OmniRoute usage/cost, and one full same-task GUI workflow combining saved group, live planner, Executor/result, cancellation and shutdown remain **UNKNOWN**. Sprint 16B stays **IN_PROGRESS**; Sprint 17 is not started.
- Worktree has broad prior modified/untracked files. No commits or pushes; commits remain deferred to the final batch.

## Live local OmniRoute + Executor acceptance (2026-11-16)

- Two live Planner attempts are retained as failures: task `d2c6064d-7602-4fba-a0d4-d40727dfab90` returned non-JSON (`omniroute_planner_output_invalid`); task `a3173b3c-0e1f-4111-82c0-218a84eeb7c6` returned JSON but failed strict validation (`plan_schema_invalid`). The latter recorded provider-reported usage despite validation failure. Neither result was accepted as a plan or executed.
- Tightened the Planner prompt with the exact schema and a canonical JSON example; added `response_format={"type":"json_object"}` support for OmniRoute and retained reported usage before validating output. Focused tests passed: OmniRoute transport/response-format suite **11/11**; Planner prompt, reported-usage persistence, invalid-output handling **3/3**.
- Live GUI task `95c6b3cf-3da1-4c6b-9bd3-ff344bf8b4a3` selected and persisted `kardo-local`, then completed analysis with an approved two-step plan. OmniRoute request `6f5e8edc-b50d-41f7-ad08-04c840d778ca` reported provider `ollama`, model `qwen2.5:1.5b`, input/output **272/165**, cost `0.0000000000` with status `free_or_unpriced`. The Planner `token_usage` row exactly matches provider telemetry. Cost is reported as free/unpriced, not independently price-verified.
- The real GUI showed Executor `running` with Cancel available, then `completed`. App Server turn `01a1e5f4-e07b-77a1-b56c-9d2bd43cefa0` succeeded. In its isolated workspace only `result.txt` exists; it is 20 bytes including newline and byte-equal to `KARDO_LOCAL_JSON_OK\n`; SHA-256 `65C3FA028AD205843CAA363ED7E321ED844AEB513BABECF35375F398E923D4C8`. The GUI was closed normally; the owning Tauri dev session exited 0, and the current GUI/backend/Vite processes were absent afterward.
- This run exposed aggregate accounting double-counting: before the fix its `ai_prompt_runs` total included the 290-token Executor estimate plus 19,122 provider-reported input tokens. The per-operation rows were correct. `finish_executor` now derives run totals from the durable per-operation `token_usage` rows and marks the aggregate `reported` only when every component is reported. The live rows for this run sum to **19,394 input / 219 output, reported** (Planner 272/165 + Executor 19,122/54); the historical aggregate row is intentionally left unchanged as evidence of the pre-fix behavior.
- Regression test `test_authenticated_api_prepares_and_lists_run_without_leaking_context_in_run_record` passed **1/1** after the aggregation fix. `git diff --check` passed. The earlier full backend suite **106/106**, desktop production build, and `cargo check --locked` remain the last full-suite/build evidence; this continuation changed only Python backend code and ran targeted tests. No commit/push.

### Current acceptance matrix

| Criterion | State | Evidence / remaining gap |
|---|---|---|
| Executor start, progress, success/failure/timeout, persisted state | PASS with limits | Latest real GUI showed running then completed; App Server turn succeeded. Fixtures cover failure/timeout and restart persistence. The current live run itself was not restarted mid-task. |
| Cancellation is non-success and launched resources close | PASS with limits | Prior real GUI cancellation was recorded cancelled/interrupted and its task process PIDs were absent after cancel. Latest successful run closed naturally. No process PID snapshot was captured for the latest successful turn. |
| Verifiable result and duplicate/replay protection | PASS with limits | Latest exact output file was independently byte-checked and hashed; output hash is persisted; duplicate suppression is fixture-tested. App's generic `task_result_validation` marker remains `UNKNOWN`. |
| OmniRoute provider/model/reported usage reconciliation | PASS with limits | Live Ollama/qwen route reported 272/165; operation ledger matches. Correct aggregate calculation is regression-tested. Provider cost is `free_or_unpriced`; no independent tariff verification. |
| Real GUI create, group choice, analysis, Executor, progress, result, cancellation and shutdown | PASS with limits | Latest GUI completed selected `kardo-local` planning, explicit plan/execution approval, running/completed Executor, exact file result and natural close; prior GUI task proves cancellation. Latest completed run did not exercise cancellation in the same task. |
| Actual usage distinct from estimates; unknown cost stays unknown | PASS with limits | Provider/operation counters are `reported`; budget estimates are separate. Mixed aggregates remain estimated; price is not independently known. |
| Sprint 16B | IN_PROGRESS | Real GUI/provider use, exact output artifact, cancellation and focused tests are evidenced, but the task requires every criterion to be PASS: generic result semantic validation and latest successful Executor child-process cleanup remain UNKNOWN. Do not start Sprint 17. |

## Sprint 16B acceptance checkpoint (2026-11-16)

| Mandatory criterion | Status | Evidence and limits |
|---|---|---|
| Executor lifecycle: start, progress, success/failure, timeout, clean close, restart consistency | PASS | Real GUI task `95c6b3cf-3da1-4c6b-9bd3-ff344bf8b4a3` ran through Codex App Server, showed `running` then `completed`, and its turn succeeded. Fixture tests cover failure, timeout, and backend-restart persistence. The Tauri dev session exited naturally with code 0 and the current backend was absent after close. |
| Cancellation is non-success and launched resources close | PASS | Real GUI cancellation task `33004f2d-cd5c-4288-b91e-8f450c2fdac4` ended `cancelled`; its Executor turn was interrupted and the recorded task-specific Codex/PowerShell/sleeper PIDs were absent afterward. Historical orphan groups from 2026-11-15 are separate unresolved processes and were preserved; they are not attributed to this cancellation run. |
| Verifiable result records and duplicate/replay protection | PASS | In the live task workspace, `result.txt` was re-read and independently byte-compared to `KARDO_LOCAL_JSON_OK\n`: 20 bytes, SHA-256 `65C3FA028AD205843CAA363ED7E321ED844AEB513BABECF35375F398E923D4C8`. The output hash is persisted; duplicate suppression is covered by regression tests. The generic semantic-validation field remains `UNKNOWN` for arbitrary tasks; no general semantic correctness is claimed. |
| OmniRoute provider/model/usage reconciliation | PASS | The saved `kardo-local` GUI group produced request `6f5e8edc-b50d-41f7-ad08-04c840d778ca`, provider `ollama`, model `qwen2.5:1.5b`, reported input/output `272/165`; the per-operation ledger matches. The provider marked cost `free_or_unpriced`; no monetary cost is asserted. |
| Real GUI task creation, group selection, execution, progress, result, cancellation and shutdown | PASS | Successful same-task GUI flow selected `kardo-local`, generated/approved the plan, executed with Codex App Server, showed progress, and produced the exact verified file. Cancellation was validated in a separate real GUI task. The GUI closed naturally (Tauri exit 0); current backend and Vite listener were absent afterward. |
| Actual usage separated from estimates; missing/unpriced values remain explicit | PASS | Provider-reported Planner counters and per-operation ledger are `reported`; estimates remain separately labeled. Aggregate double-counting was fixed to sum durable operation rows and preserve provenance; focused regression passed. Cost remains explicitly `free_or_unpriced`, not a fabricated monetary amount. |

### Verification record and unresolved acceptance gates

- `apps/backend/tests/test_omniroute.py`: **11/11 passed**; Planner schema/usage/failure-path tests: **3/3 passed**; final run-aggregate regression: **1/1 passed**. Earlier full backend suite: **106/106 passed**; desktop production build and `cargo check --locked`: **PASS** before the final Python-only aggregation change. No full suite/build was repeated after that narrow change.
- `git diff --check`: **PASS** on the changed implementation and documentation.
- Latest successful Executor child PID snapshot was not captured. Cancellation-specific process absence and natural GUI/backend shutdown were captured. Three historical orphan groups (roots `10952`, `20032`, `9816`; helper children `8812`, `13180`, `14076`) remain untouched because their active ownership/state could not be excluded; they remain a separate cleanup risk.
- Generic `task_result_validation` remains `UNKNOWN` for arbitrary task semantics. This live requested output was independently verified byte-for-byte and its hash is stored, but that does not satisfy general semantic validation for arbitrary tasks.
- Latest successful Executor child PID snapshot was not captured. Cancellation-specific process absence and current backend natural shutdown are proven, but the missing latest-success process-tree evidence remains an acceptance gap. Historical orphan groups also remain untouched as a separate risk.
- Sprint 16B remains **IN_PROGRESS**; Sprint 17 remains **NOT STARTED**. No commit or push was made; final-batch commit policy is preserved.

### Additional post-fix GUI retest attempt

- After the final Python aggregate fix, a fresh Tauri dev build completed and the real GUI opened with backend and local Ollama healthy. An additional task was not created: the Planner combo popover was hosted in a separate Edge WebView surface and the computer-use target rejected the click even after its required focus refresh/retry. No provider request or task side effect occurred.
- The dev app was stopped and a process check found no current Kardo desktop process or Vite listener. This optional post-fix GUI retest is **NOT COMPLETED**; aggregate behavior has the focused 1/1 regression test, while live GUI/provider/per-operation reconciliation evidence remains the earlier successful task above.

## Executor artifact verification and process evidence continuation — 2026-11-16

- Added an optional per-task expected artifact contract: relative file path plus expected SHA-256. The UI and Tauri command pass the assertion into the task record and approved Executor prompt. Backend verification rejects absolute/traversal/symlink/non-file paths, calculates bytes and SHA-256, and only marks task result validation `passed` when the hash matches. A mismatch or missing asserted artifact fails the task; tasks without an assertion retain `UNKNOWN`.
- Executor evidence now records Toolhelp descendant snapshots while the turn is running, at poll intervals, before root shutdown, and after shutdown cleanup. Entries include PID, parent PID, image, process creation time, root identity, cleanup result, and capture timestamp. A fixture run completed with clean descendant cleanup and both running/closing snapshots.
- Tests: expected-artifact validator **2/2 PASS** (match, mismatch, traversal, symlink rejection); App Server fixture API task with expected-artifact assertion and process snapshots **1/1 PASS**; Windows process-tree child cleanup **1/1 PASS**; full backend suite **114/114 PASS**; desktop `npm run build` **PASS**; Tauri `cargo check --locked` **PASS**.
- Real GUI with the new artifact fields was opened and inspected. A fresh end-to-end task was not submitted: selecting the Planner group opened an Edge WebView surface whose input was rejected (`point ... is over msedgewebview2.exe`); the focus retry and Escape dismissal also failed (`no monitor found for window`). No additional task/provider inference side effect occurred. The app and Vite listener were then stopped and absent.
- Consequently, artifact validation and active-process snapshots are proven by automated fixture tests, not by a new authenticated live GUI turn. Earlier real GUI Planner/provider use, Executor completion/output check, and separate cancellation evidence remain as recorded above. Latest production-path live Executor process-tree evidence is still **UNKNOWN**. Provider cost remains `free_or_unpriced`/unknown. Sprint 16B stays **IN_PROGRESS**; Sprint 17 remains **NOT STARTED**. No commit/push.

## Supervisor EOF and fresh desktop shutdown — 2026-11-16

- Backend shutdown reader now treats actual stdin EOF as supervisor loss and requests orderly server exit; explicit `shutdown` remains supported and blank lines do not shut the server down.
- Added subprocess regression `test_backend_stops_when_supervisor_closes_stdin`; final focused process lifecycle run: **2 passed** (explicit shutdown and EOF shutdown).
- Fresh real desktop: launched Tauri dev GUI, confirmed backend health and connected integrations, closed the app via the window close button. Tauri session exit code **0**; new backend PID 15780 and child 27412 absent; Vite 1420 absent. No model inference issued. Current natural GUI backend shutdown **PASS**.
- Separate audit found older orphan groups (roots 10952/20032/9816 and children 8812/13180/14076) whose original parents disappeared. The Codex-runtime children had loopback listeners and accumulated CPU; they were not terminated because they may contain active runtime state. This is a historical resource leak and remains **UNKNOWN/FAIL** for those sessions.
- Provider live usage/cost and live OmniRoute route remain UNKNOWN. Sprint 16B is still IN_PROGRESS; Sprint 17 remains gated.

## EOF supervision and fresh GUI lifecycle — 2026-11-16

- Backend supervisor reader treats pipe EOF as a request for orderly shutdown, preventing backend processes from surviving unexpected Tauri parent loss. Explicit `shutdown` remains supported; blank lines are ignored.
- Subprocess lifecycle suite after final code change: **2/2 PASS** (explicit shutdown; stdin EOF shutdown).
- Real Windows Kardo window was opened and closed normally. Tauri dev session exit code 0; backend PID 15780 and Codex-runtime child PID 27412 were absent after close, as was Vite listener 1420. No inference was sent. Fresh GUI shutdown **PASS**.
- Separate process audit found old orphan groups roots 10952/20032/9816 and children 8812/13180/14076. Parent Tauri PIDs are absent; the helper descendants have loopback listeners and accumulated CPU time. They were preserved because they may represent active runtime state. Prior-session cleanup is **FAIL/UNKNOWN**.
- Live OmniRoute provider usage/cost reconciliation remains UNKNOWN. Sprint 16B remains IN_PROGRESS; Sprint 17 is gated.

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

## Sprint 16B final acceptance � 2026-11-17

- The schema-13 cancellation migration was loaded by the real desktop backend (`Connected � database schema 13`). `PRAGMA foreign_key_check` and existing-record preservation passed in `test_backend.py`; the full backend suite is **116/116 PASS** after updating token-accounting fixtures to expect migration 13. A prior full-suite attempt failed 8 tests solely on stale expected version 12; this was corrected and the complete suite then passed.
- Real GUI success task `fcf4bdad-023f-48f2-9548-47bfe2f5616e` used `OmniRoute / kardo-local` (Ollama `qwen2.5:1.5b`) and the real Codex App Server Executor. Planner reported 272/165 tokens; the ledger matched. Task result validation passed against the exact expected workspace file/hash (24 bytes, SHA-256 `85de17f2360170ddfadca526a47908fcccd3bac1c411f3df48de4a7abbec5cea`). Executor root PID 17936 exited code 0 without forced termination; observed descendants were identity-checked and cleanup closed with no remaining/denied/error PIDs. The task and run persist their evidence.
- Real GUI cancellation after migration 0013: task `e6f8fd97-f3b5-4e39-b13f-5173d8f254e6`, Codex turn `01a1e632-d91d-7a12-a6f6-b8cd0286902b`, App Server root PID 26108. UI, task row, orchestration row, and nested executor result all show `cancelled`; reason `executor_turn_interrupted`; result is null and validation `not_succeeded`. Root exited 0 without forced termination; Toolhelp snapshots include child `codex.exe` PID 3436 and transient descendants with creation times; all captured PIDs were absent on follow-up. The app window then closed naturally; Tauri session exit code was 0.
- Read-only DB inspection exposed the prior outcome's top-level `executor_state` remaining `running` after cancellation even though nested state and task were cancelled. Fixed `finish_executor` to persist the final effective state at top level and added a fixture assertion. The corrected code passed the focused API fixture test and the final full suite (116/116).
- Provider usage reconciliation is **PASS** for reported counts/model/provider and durable operation ledger. The provider describes the local route as `free_or_unpriced`; exact monetary cost remains **UNKNOWN** and is presented as such. No unverified amount is claimed.
- Artifact/hash validation proves the declared result contract, not semantic correctness for arbitrary tasks; tasks without an expected-artifact assertion remain `UNKNOWN` by design. Historical orphan process groups listed above in earlier entries remain untouched and are not attributed to the two verified current task trees.

### Final acceptance matrix

| Sprint 16B criterion | Status | Evidence |
|---|---|---|
| Executor start/progress/success/failure/timeout/restart state | PASS | Real GUI `fcf4...` showed running/completed; App Server succeeded; failure/timeout/restart persistence covered by fixture tests; state persisted in DB. |
| Cancellation remains non-success | PASS | Live GUI task `e6f8...`: task, orchestration, run and nested executor all cancelled; null result; interrupted reason. Corrected top-level outcome also asserted by fixture test. |
| Owned process cleanup | PASS | Success root 17936 clean exit and descendants closed; cancellation root 26108 exit 0, not forced, captured descendants absent after cancellation. |
| Verifiable result and duplicate/replay protection | PASS | Live declared artifact exact hash accepted/persisted; mismatch and path safety tests; duplicate suppression/idempotency tests. |
| Provider/model/actual-usage reconciliation | PASS | Live `ollama/qwen2.5:1.5b` Planner reported 272/165; per-operation ledger agrees; estimates remain separate. |
| Monetary cost | UNKNOWN (reported honestly) | Route is `free_or_unpriced`, no tariff value is claimed. Unknown is an allowed data outcome, not a fabricated cost. |
| Real GUI task/group/plan/approval/Executor/progress/result | PASS | Live task `fcf4...` traversed selected group, approved plan, real Executor, progress and declared file verification. |
| Real GUI cancellation and natural shutdown | PASS | Live cancellation `e6f8...`; GUI closed naturally, Tauri session exit 0, backend tree cleaned. |
| Migration and restart consistency | PASS | Migration 0013 row/FK preservation tests; existing task/run state persisted after app backend restart; schema 13 reported in GUI. |
| Tests and worktree hygiene | PASS | Full backend suite 116/116; desktop build and `cargo check --locked` had passed in this continuation; `git diff --check` recorded at final review. No commit/push. |

Sprint 16B is **COMPLETED**. Sprint 17 is **NOT STARTED**. Commits remain deferred to the user's final batch. Historical process groups and unknown exact tariff remain documented limitations; neither is represented as a clean/current-run failure.

## Post-audit live revalidation � 2026-11-17 (authoritative addendum)

A read-only database audit showed that earlier live runs `fcf4...` and `e6f8...` predated the `outcome.executor_state` persistence fix: their top-level run field remained `running`, despite task state and nested executor state being terminal. Those runs do not prove the final field behavior. The final source change is `apps/backend/kardo_backend/app.py` and the regression assertion is in `apps/backend/tests/test_ai_orchestrator.py`.

Re-ran the GUI against the current code:

- Success task `c40c13fe-8ef5-4366-be83-7fd2d41ab5f8`, run `936259f0-3ac6-4936-85d1-9a4c37f5f022`: task/run/top-level/nested executor states all `completed`/`succeeded` as applicable. Planner provider/model `ollama/qwen2.5:1.5b` reported **256/115** tokens; operation ledger rows are Planner **256/115 reported** + Executor **17,273/59 reported**, totaling **17,529/174 reported**, exactly matching the run. `result.txt` is **32 bytes** and the independent hash matches expected and persisted SHA-256 `9b6ecfaacb231710b6445b2453939d1a5e8d8fe96a48ade0aac3b9d78bfb70cf`. Executor root PID **21056** exited **0**, forced=false; cleanup closed with no remaining PIDs. Current process query found all 12 recorded root/descendant PIDs absent.
- Cancellation task `2e190dd5-8e65-48e8-be56-275be57279b8`, run turn `01a1e63f-f8a5-7672-9230-0892c82d6c85`: task, orchestration, run, top-level outcome and nested executor all `cancelled`; `result_json=null`, validation `not_succeeded`, reason `executor_turn_interrupted`. Executor root PID **26468** exited **0**, forced=false. Toolhelp recorded 10 descendants during the first running snapshot and child identity PID **25352**; final cleanup closed with empty remaining/denied/error lists. All 11 root/descendant PIDs from snapshots were absent on exact post-run PID query. UI showed cancelled. The app closed naturally and its Tauri session exited **0**.
- An earlier new cancellation task (`938c0ac4-0bbb-4d15-97b1-c6cd4fe8522f`) was not executed: its Planner proposed an unrelated �workspace unchanged� plan. It remains unapproved, and no Executor or workspace mutation followed. A fresh task with explicit 60-second wait + marker steps produced the correct reviewed plan and supplied the live cancellation evidence above.

The final full backend test suite remains **116/116 PASS** after the run-state fix. `npm run build`, `cargo check --locked`, `git diff --check`, and two current-code Tauri dev sessions (both natural exit 0) passed. The stronger post-fix live evidence supersedes earlier UNKNOWN notes concerning the final run-state field.

Final status: Sprint 16B **COMPLETED**; Sprint 17 **NOT STARTED**. Monetary cost stays `UNKNOWN`/`free_or_unpriced`; no tariff is invented. Commits and pushes remain deferred.

## Post-completion tariff benchmark addendum - 2026-11-17

The user requested GPT-6 Luna's OpenAI standard uncached-token rates as a comparison basis for other identified models. The implementation now labels that calculation `gpt_6_luna_reference_uncached_input`, schedule `openai-gpt-6-luna-benchmark-2026-11-17-v1`, separate from provider-reported actual charges. Exact OpenAI GPT-6 model prices retain their official schedule. OmniRoute fixture regression: 15/15 PASS. This adds no live billing evidence; exact invoice cost remains unknown where not reported.
## Reopened acceptance audit - 2026-11-17

The latest user direction explicitly keeps Sprint 16B open. Do not erase prior completion evidence; it is historical until re-audited against the current acceptance state. Required re-audit: (1) Executor lifecycle including timeout/restart, (2) cancellation and result/process-tree verification, (3) live provider/model/usage reconciliation with unknowns kept explicit, and (4) one real GUI acceptance flow. Sprint 16B remains IN_PROGRESS; Sprint 17 remains BLOCKED.
## Acceptance re-audit - 2026-11-17

No successful Sprint 16B tests were rerun because there was no implementation change. Existing concrete evidence was reviewed:

| Required area | Current recorded result | Evidence and limit |
|---|---|---|
| Executor lifecycle | PASS with fixture/live split | Real GUI execution shows running/completed and successful Codex App Server turn; failure, timeout, and restart persistence have fixture/backend evidence. No claim of live timeout injection. |
| Cancellation and result verification | PASS for declared-result flow | Real cancellation is non-success and captured task-specific PIDs were absent afterward. A successful declared artifact was independently byte/hash verified; generic semantic correctness for arbitrary tasks remains UNKNOWN by design. |
| Provider usage reconciliation | PASS for recorded live local route; actual cost UNKNOWN | Saved OmniRoute request records provider/model and reported token counts matching KARDO's operation ledger (`ollama`, `qwen2.5:1.5b`, input/output 272/165). Provider says `free_or_unpriced`. The source-backed GPT-6 Luna comparison estimate is `$0.000109700000` using schedule `openai-gpt-6-luna-benchmark-2026-11-17-v1`; it is not the provider's bill. Historical persisted estimate for that request was not re-queried. |
| Real GUI acceptance | PASS with separate success/cancel runs | Selected group, approved plan, execution/progress/result, and natural shutdown are recorded; cancellation was validated in a separate GUI task. The success and cancellation were not the same task. |

Sprint 16B remains **IN_PROGRESS** per current user direction pending explicit closure review of generic semantic outcomes and actual provider billing. The declared-artifact result evidence and usage counts are verified; tasks without declared result assertions remain UNKNOWN by design. The Luna comparison estimate is separate from actual cost and does not resolve provider billing. Preserve the above evidence; do not relabel UNKNOWN as PASS. Sprint 17 remains BLOCKED by the earlier sprint gates.
## Focused test contract refresh - 2026-11-17

- Gitleaks flagged a newly added test-fixture string that looked like an API token. Replaced it with `token=example-placeholder`; no production code changed.
- `OmniRouteCompletion` gained required estimate metadata fields. Updated three test fixture constructors to pass explicit `None` where that fixture has no estimate, and updated planner usage assertions to expect `UNKNOWN` for absent estimate/basis/schedule.
- Targeted validation: `test_ai_orchestrator.py` **14/14 PASS**, `test_codex_adapter.py` **6/6 PASS**. Earlier failures before the assertion updates are recorded in `docs/progress.md`.
- The usage reconciliation still keeps provider-reported monetary cost separate from the GPT-6 Luna comparison estimate; actual provider billing and generic semantic correctness without a declared expected result remain UNKNOWN. Keep Sprint 16B IN_PROGRESS pending all mandatory acceptance review.
## Status after authorized CI bootstrap - 2026-11-17

No Sprint 16B implementation or acceptance rerun was needed for the GitHub CI bootstrap. Retain the preceding evidence: executor lifecycle, cancellation/process cleanup, declared-result bytes/hash, live GUI workflow, and local OmniRoute usage reconciliation. Keep actual provider billing and unasserted generic task semantics UNKNOWN; Sprint 16B remains IN_PROGRESS and Sprint 17 BLOCKED. CI run 44108834610 is outside Sprint 16B's technical implementation and did not change its evidence.

## Sprint state after Hosted CI artifact verification - 2026-11-17

The GitHub transfer/CI work did not change Sprint 16B implementation or test evidence. Its recorded executor, cancellation/process cleanup, declared-result hash, GUI lifecycle, and local OmniRoute token reconciliation remain as documented above. Actual provider billing and unasserted generic semantics remain UNKNOWN; Sprint 16B stays IN_PROGRESS, Sprint 17 BLOCKED. The follow-up in Sprint 16A's manifest code is not evidence for any Sprint 16B criterion.

## Hosted CI final verification note - 2026-11-17

Run 44117365174 completed successfully and its installer manifest/source artifacts were verified. This is Sprint 16A evidence only. Sprint 16B implementation and acceptance evidence were not rerun or changed; preserve the prior statuses and limitations above. Sprint 16B remains IN_PROGRESS; Sprint 17 BLOCKED.

## Closure determination - 2026-11-17

Re-read the required acceptance statement and this task's latest acceptance matrix against the recorded source/tests/runtime evidence. Required rows for lifecycle, cancel semantics, owned process cleanup, verifiable declared result/replay protection, provider/model/reported usage reconciliation, GUI success/cancel, migration/restart, and test hygiene are PASS. The latest hosted workflow also ran the backend suite successfully on the corresponding code lineage; previous live GUI evidence was not repeated.

The separate monetary field is UNKNOWN when the provider reports `free_or_unpriced`; actual invoice data is not a mandatory condition. The mandatory behavior is to distinguish reported versus estimated usage/cost and show unknowns honestly. Generic semantic accuracy when a user declares no expected result is likewise not a mandatory criterion; the declared-artifact contract has live byte/hash verification. These are recorded product limitations, not hidden PASS claims.

**Sprint 16B: COMPLETED (2026-11-17).** Sprint 17 remains BLOCKED by Sprint 16A's isolated Windows 11 SmartScreen/MOTW requirement.

## Current dependency gate - 2026-11-17

Sprint 16A remains BLOCKED: a real Sandbox guest is available, but the Private GitHub Actions artifact cannot be fetched by guest Edge until GitHub authentication is completed there. Do not start Sprint 17. Sprint 16B remains COMPLETED as previously recorded.
