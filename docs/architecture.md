# Architecture

## Product boundary

Kardo is a local-first orchestration application for Windows 11 x64. Codex CLI's supported app-server integration owns model execution, tool execution, conversation turns, approvals, and session events. Kardo owns durable tasks, routing decisions, authorization policy, memory retrieval, budgets, and the desktop experience.

## Process layout

```text
Tauri 2 + React UI
        | authenticated local IPC / loopback API
Python FastAPI sidecar
  | SQLite (WAL, migrations)
  | Codex app-server adapter -> isolated Kardo CODEX_HOME
  | optional OmniRoute / Ollama / Mem0 connectors
```

The backend is packaged as a sidecar. The UI must not invoke arbitrary shell commands. Connector processes use explicit argument arrays, bounded timeouts, and captured redacted diagnostics.

## Data boundaries

- Program files: `%LOCALAPPDATA%\\Kardo\\app`
- Managed runtimes and services: `%LOCALAPPDATA%\\Kardo\\runtime` and `services`
- User data: `%LOCALAPPDATA%\\Kardo\\data`
- Logs, backups, and cache: sibling `logs`, `backups`, and `cache` directories
- Codex configuration and auth: isolated Kardo-specific `CODEX_HOME`; user-global `.codex` is out of scope
- Obsidian: user chooses an existing vault or creates a new one; never mutate an existing vault during setup without explicit choice

## Model catalog and profiles

The four requested profile names are product policy targets, not permission to hard-code model identifiers or unsupported reasoning values. At runtime, inspect the installed Codex version's supported model metadata and preserve its built-in catalog when adding profile aliases. Context limits and compaction thresholds must be based on verified metadata. Qwen is routed through the configured local provider only after model availability is checked.

## Delivery stages

See `tasks/SPRINT-00.md` through `tasks/SPRINT-18.md`. A dependent sprint cannot be declared complete until its acceptance evidence is recorded. Online/offline installers and clean Windows acceptance are separate final release gates.
