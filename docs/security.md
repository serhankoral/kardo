# Security design

## Baseline controls

- Bind FastAPI and managed local services to loopback only.
- Authenticate desktop-to-backend requests with a short-lived per-run token; store it outside logs and rotate it on restart.
- Restrict CORS to the required Tauri origins.
- Apply filesystem scopes before any read/write/execute action. The LLM is never the authorization authority.
- Require explicit approval for critical actions and make approvals single-use, scoped, and auditable.
- The optional Gemini Notebook connector uses only the official system-browser OAuth flow with PKCE and the read-only notebook scope. Keep the authorization-code callback loopback-only, validate one-time state, disable HTTP access logs for code-bearing redirects, keep refresh tokens in current-user DPAPI, and never use API keys, ADC, embedded browser sessions, or private endpoints.
- Launch subprocesses with argument arrays, explicit working directories, environment allowlists, and timeouts.
- Docker workloads require a single-use approval scoped to canonical workspace, pinned image, timeout, and exact command. Keep container network disabled, root filesystem read-only, writable mounts workspace-only, and outputs bounded; timeout/cancel may stop only the container ID recorded by that invocation. Do not expose execution until the desktop approval UI can issue an explicit scoped grant.
- Redact credentials, OAuth tokens, API keys, and authorization headers from logs and errors.
- Keep API/provider secrets in Windows Credential Manager or DPAPI-backed storage; expose them only to the selected provider adapter for the active request. Never include them in prompts, process arguments, persisted task content, telemetry, or logs.
- Before sending Consultant context to a remote provider, apply the user's provider/privacy choice and consent policy. Do not silently move local-only or sensitive tasks to a cloud provider when a local provider or Codex route is unavailable.
- Mem0 queries leave the device only after explicit per-search consent; the API key uses current-user DPAPI and scope IDs are hashed. SQLite memory search remains local, and Obsidian export is explicit, additive, and refuses overwrites.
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

## Sprint 16 release risk register (2026-11-16)

| Risk | Current evidence | Release classification | Required closure |
|---|---|---|---|
| Task-to-Codex workflow is wired but lacks authenticated live acceptance | Sprint 16B adds execute/cancel routes, one-use grants, task/run persistence and fixture lifecycle coverage; no authenticated live model turn was issued | **Release-blocking** | Complete Sprint 16B and prove a user-authorized task reaches the existing Codex app-server adapter, records outcome/usage, resumes safely, and reports failure without losing state |
| Desktop cannot grant scoped execution approval | UI explicitly remains fail-closed; backend one-use approval unit/API integration checks pass | **Release-blocking for execution features** | Implement and verify explicit UI grant/revoke flow; keep execution inaccessible before it exists |
| Installer and signed Windows artifacts are absent | No clean-VM setup, Authenticode signature, or release artifact evidence in Sprint 16 | **Release-blocking for distribution** | Complete the Windows runner, installer, and clean Windows acceptance gates without changing machine security policy |
| Cargo.lock contains two non-Windows RustSec warnings | `cargo-audit 0.23.0` reports `glib 0.18.5` unsoundness and `proc-macro-error 1.0.4` unmaintained; both enter through GTK/Linux crates, and neither appears in the `x86_64-pc-windows-msvc` dependency graph. No fixed version is available for `proc-macro-error`. | Non-blocking for the Windows-only release target; **open for any Linux release claim** | Re-audit before any additional target is supported; revisit when the dependency chain provides fixed releases |
| Optional Gemini Notebook and Mem0 accounts are not live-tested | Contract/fixture tests pass; user-owned OAuth/API credentials were not supplied for live service checks | Non-blocking for core offline operation; enabled connector claims remain unverified | Test only after the user configures the account and consent in KARDO |
| WSL workload provider is unavailable on this host | No user WSL distro exists; explicit selection fails closed; restricted Docker path has separate live smoke evidence | Non-blocking where Windows/Docker execution is available | Recheck on a supported WSL workload host if WSL distribution support is claimed |

Sprint 16 validation found no npm vulnerabilities after the locked Vite/esbuild patch update, and the Python environment reports no broken requirements. RustSec's two all-target warnings and Windows target exclusion are recorded in `docs/testing.md`; signed release-artifact checks remain open for the later Windows release sprints.

## OmniRoute credential handling (2026-11-16)

The desktop sends an entered OmniRoute inference credential only to authenticated loopback API routes. The backend stores it as a Windows current-user DPAPI-protected blob under the KARDO data directory. Model discovery decrypts it for the catalog request; the Consultant adapter decrypts it only for the explicitly selected completion request. The key is not returned to the WebView or written to task records. Removing the credential deletes the protected blob. DPAPI roundtrip and API redaction were tested. Fixture completion tests pass; no live provider request was made in this verification.

## Task result artifact assertions (2026-11-16)

Expected artifact validation is opt-in and scoped to the canonical task workspace. The task accepts only a relative path and a 64-hex SHA-256; traversal and symlink paths are rejected, and no artifact content is copied into audit records. Only size, path, expected/actual hash and pass/fail state are persisted. An absent assertion never implies semantic success.