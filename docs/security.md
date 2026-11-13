# Security design

## Baseline controls

- Bind FastAPI and managed local services to loopback only.
- Authenticate desktop-to-backend requests with a short-lived per-run token; store it outside logs and rotate it on restart.
- Restrict CORS to the required Tauri origins.
- Apply filesystem scopes before any read/write/execute action. The LLM is never the authorization authority.
- Require explicit approval for critical actions and make approvals single-use, scoped, and auditable.
- Launch subprocesses with argument arrays, explicit working directories, environment allowlists, and timeouts.
- Redact credentials, OAuth tokens, API keys, and authorization headers from logs and errors.
- Keep CODEX_HOME isolated from the user's global Codex configuration and hooks.
- Use Windows Credential Manager or DPAPI for secrets; never bundle credentials.
- Preserve data and user-selected vaults on uninstall.

## Release gates

Before release, validate loopback binding, origin checks, approval replay protection, path traversal, subprocess argument handling, secret redaction, updater/download hashes and signatures, and uninstall data preservation. Unverified controls must be reported as open risks.
