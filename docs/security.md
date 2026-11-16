# Security design

## Baseline controls

- Bind FastAPI and managed local services to loopback only.
- Authenticate desktop-to-backend requests with a short-lived per-run token; store it outside logs and rotate it on restart.
- Restrict CORS to the required Tauri origins.
- Apply filesystem scopes before any read/write/execute action. The LLM is never the authorization authority.
- Require explicit approval for critical actions and make approvals single-use, scoped, and auditable.
- Launch subprocesses with argument arrays, explicit working directories, environment allowlists, and timeouts.
- Redact credentials, OAuth tokens, API keys, and authorization headers from logs and errors.
- Keep API/provider secrets in Windows Credential Manager or DPAPI-backed storage; expose them only to the selected provider adapter for the active request. Never include them in prompts, process arguments, persisted task content, telemetry, or logs.
- Before sending Consultant context to a remote provider, apply the user's provider/privacy choice and consent policy. Do not silently move local-only or sensitive tasks to a cloud provider when a local provider or Codex route is unavailable.
- Bound orchestrator wall-clock time, prompt/output size, token budget, and Planner/Consultant iteration count. Cancellation and timeout must stop the active call and leave a truthful incomplete/failed run record.
- Treat all Planner, Consultant, memory, and Codex output as untrusted data. Validate structured plans/results and route every proposed tool or file operation through the existing authorization policy and Codex app-server approval flow.
- Keep CODEX_HOME isolated from the user's global Codex configuration and hooks.
- Use Windows Credential Manager or DPAPI for secrets; never bundle credentials.
- Preserve data and user-selected vaults on uninstall.
- Never execute or load an update artifact before validating its signed manifest, trusted publisher, byte length, and SHA-256 against an allowlisted release source.
- Require user consent before installing or restarting. Update checks transmit only the minimum release-query metadata and never workspace, task, memory, transcript, credential, or token data.
- Quiesce app-managed work before backup or migration. Use SQLite's online backup API for WAL databases; verify the backup before applying changes. Keep a recoverable previous app version and restore snapshot until post-update checks pass.
- Do not bypass, disable, or weaken Windows Application Control, Defender, or other platform security policy to run development or update artifacts.
- Build release executables only on an authorized Windows runner. Separate untrusted test jobs from protected signing jobs; do not expose signing identities to pull-request code or store private keys in the repository or runner image.
- Verify Authenticode publisher, chain, timestamp, and SHA-256 for every shipped PE file and final NSIS setup executable after signing. The signed manifest must bind the exact final hashes.
- The planned PowerShell installer must itself have a trusted Authenticode signature. Never tell users to use `ExecutionPolicy Bypass`, change execution policy, add a security exception, or elevate to get around a blocked script.
- Both installer entrypoints verify the same signed release manifest and application payload before installation or update. A Smart App Control-enabled Windows 11 acceptance test must execute both methods with protection left enabled and reject unsigned/tampered artifacts.

## Release gates

Before release, validate loopback binding, origin checks, approval replay protection, path traversal, subprocess argument handling, secret redaction, updater/download hashes and signatures, and uninstall data preservation. Unverified controls must be reported as open risks.

## Sprint 02 implementation status (2026-11-16)

The backend now has a tested authorization foundation: approvals are issued only by a user principal, bound to a canonical action digest, expire within ten minutes, and are consumed atomically once. Audit rows contain scope hashes and reason codes, never approval tokens or raw targets. Workspace resolution rejects traversal and resolves Windows directory junctions before checking containment. Process execution uses an executable allowlist, argv arrays, workspace-only working directories, bounded timeouts, a minimal inherited environment, and explicit approval. The API middleware additionally enforces loopback peers, allowlisted origins, loopback Host values, and bearer authentication.

The authenticated task-management API now uses these primitives for project-scoped read/propose actions, and the internal claim operation requires a single-use EXECUTE approval. Codex turn execution and the desktop approval flow are not implemented yet; the task API does not expose task execution over HTTP.
