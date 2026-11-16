# Codex app-server integration

## Version and transport

KARDO currently targets Codex CLI/app-server **0.167.2**. The backend launches the native Codex executable directly with `app-server --stdio`; messages are newline-delimited JSON-RPC. It uses `initialize` / `initialized`, `thread/start`, `thread/resume`, `turn/start`, and `turn/interrupt`. TUI output is never parsed and KARDO does not implement a second agent loop.

The protocol schemas used during development are retained under `docs/protocol/codex-0.167.2/v2/`. Startup fails closed if the reported CLI version differs from the configured exact version.

## Data and identity isolation

The adapter requires an app-owned `CODEX_HOME` separate from the user's normal Codex home. It verifies the app-server's reported home before opening a thread. KARDO does not copy or modify global Codex configuration, hooks, or credentials. The application must later provide an official Codex sign-in flow for this isolated home; a live authenticated model turn has not yet been tested.

Thread and turn operations require an active task lease. The task claim consumes the scoped, single-use Sprint 02 execution approval. Session identifiers, turn state, and redacted app-server notifications are persisted in SQLite. Approval requests originating inside app-server are rejected by default until the desktop user-approval flow is connected; no request is auto-approved.

## Verification status

- Installed CLI reports `codex-cli 0.167.2`.
- A real app-server handshake and `thread/start` succeeded using a disposable isolated CODEX_HOME.
- Protocol fixtures pass for turn events, cancellation, resume after disconnect, version mismatch, secret redaction, and fail-closed approval requests.
- No live authenticated `turn/start` or model response has been verified. Do not present the adapter as a completed end-to-end AI workflow until first-run sign-in, user approvals, and a real task turn pass.
