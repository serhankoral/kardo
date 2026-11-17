# Repository instructions

## Architecture guardrails

- Codex CLI/app-server is the primary AI engine. Do not implement a replacement agent loop or parse Codex terminal TUI output.
- Keep task, memory, routing, authorization, and token policy in Kardo's orchestration layer.
- Preserve original model catalogs when extending them. Discover model IDs and reasoning capabilities from the installed Codex version; never assume an unverified ID or context size.
- Do not edit the user's global Codex configuration, hooks, credentials, Obsidian vault, or application data.
- Bind local services to loopback. Never log secrets or tokens.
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
