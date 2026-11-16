# Architecture

## Product boundary

Kardo is a local-first orchestration application for Windows 11 x64. Codex CLI's supported app-server integration owns model execution, tool execution, conversation turns, approvals, and session events. Kardo owns durable tasks, routing decisions, authorization policy, memory retrieval, budgets, and the desktop experience.

## Process layout

```text
Tauri 2 + React UI and Rust supervisor
  | proposed Maintenance & Update Manager (per-user; future Sprint 19)
        | authenticated local IPC / loopback API
Python FastAPI sidecar
  | AI Prompt Orchestrator (proposed; Sprint 16B)
        | Planner + Consultant roles -> Router/budget -> Codex app-server turns
        | bounded retrieval from SQLite / optional Mem0 / user-selected Obsidian
  | SQLite (WAL, migrations)
  | Codex app-server adapter -> isolated Kardo CODEX_HOME
  | optional OmniRoute / Ollama / Mem0 connectors

Future release lane (planned Sprint 16A)
  Windows CI/build runner -> tests -> Authenticode signing/verification -> NSIS setup.exe + signed manifest

Future installation fronts (planned Sprint 20)
  Kardo-Setup-x64.exe (NSIS) ----\
                                  > same signed payload + installation/update core
  Install-Kardo.ps1 ------------/
```

The backend is packaged as a sidecar. The UI must not invoke arbitrary shell commands. Connector processes use explicit argument arrays, bounded timeouts, and captured redacted diagnostics.

## Data boundaries

- Program files: `%LOCALAPPDATA%\\Kardo\\app`
- Proposed release layout: `%LOCALAPPDATA%\\Kardo\\app\\versions\\<SemVer>` with an atomically updated active-version record; the stable launcher remains in the app directory.
- Managed runtimes and services: `%LOCALAPPDATA%\\Kardo\\runtime` and `services`
- User data: `%LOCALAPPDATA%\\Kardo\\data`
- Logs, backups, update history, and cache: sibling `logs`, `backups`, `maintenance`, and `cache` directories under Kardo's per-user data boundary.
- Codex configuration and auth: isolated Kardo-specific `CODEX_HOME`; user-global `.codex` is out of scope
- Obsidian: user chooses an existing vault or creates a new one; never mutate an existing vault during setup without explicit choice

## Model catalog and profiles

The four requested profile names are product policy targets, not permission to hard-code model identifiers or unsupported reasoning values. At runtime, inspect the installed Codex version's supported model metadata and preserve its built-in catalog when adding profile aliases. Context limits and compaction thresholds must be based on verified metadata. Qwen is routed through the configured local provider only after model availability is checked.

## AI Prompt Orchestrator (proposed)

The orchestrator connects the existing Planner and Consultant roles to the Router/budget service, memory retrieval, and Codex app-server adapter. It does not add another agent loop or launch Codex through its terminal UI. The Planner turns a user request into a validated task brief; the Consultant can provide an advisory response through a configured, supported OpenAI API or another existing provider route. Codex app-server remains the primary task executor and receives execution prompts through its supported protocol.

Provider choice is deterministic from task type, verified capability, user privacy settings, availability, and budget. A configured OpenAI API is optional and requires the user's own API access; ChatGPT subscription access is not assumed to grant API access. Without API access, the user can still use the supported Codex app-server route and configured local providers. Provider fallback is visible and policy-controlled, never silent. Memory context is optional, bounded, provenance-bearing, and retrieved only from permitted SQLite/Mem0/selected Obsidian sources. Sensitive content is not sent to a remote Consultant provider without the applicable user consent.

The orchestrator records a bounded run history, stage outcomes, provider/model, and usage provenance. Full prompts are not written to logs by default. Exact costs are recorded only when the provider supplies usage and an applicable price schedule is known; estimates remain labeled as estimates. Critical operations still require the central authorization policy and any Codex app-server approval; model output cannot grant permission.

## Delivery stages

See `tasks/SPRINT-00.md` through `tasks/SPRINT-18.md`, plus the proposed Sprint 16A, 16B, 19, and 20 plans. Existing sprint scopes remain unchanged. Proposed Sprint 16B integrates the Planner/Consultant, routing, budget, Codex, and memory foundations after their owning sprints and Sprint 16 validation, before release work proceeds. Proposed Sprint 16A establishes the authorized Windows release lane; Sprint 19 adds maintenance and updates; Sprint 20 adds the second PowerShell delivery method. A dependent sprint cannot be declared complete until its acceptance evidence is recorded.

## Maintenance and updates

The proposed manager is per-user and release-transaction based. It verifies signed metadata, compatibility, artifact signatures and hashes before activation; takes a consistent SQLite backup before migrations; runs startup checks; then atomically switches to the candidate version or restores the previous version and snapshot. Detailed boundaries and unresolved trust decisions are in `docs/maintenance-update-manager.md` and proposed ADR-0002. It is not implemented in Sprint 01.

Windows desktop binaries and NSIS releases are built on an authorized CI/build runner rather than weakening a developer workstation's Code Integrity policy. Proposed ADR-0003 and Sprint 16A define that release boundary; neither is implemented or provisioned.

## Installation and distribution

The planned direct-distribution product has two user entrypoints: `Kardo-Setup-x64.exe` (NSIS) and `Install-Kardo.ps1`. They share one signed, versioned payload, manifest, per-user destination, and installation/update/uninstall transaction core. The PowerShell entrypoint verifies its own trusted Authenticode signature and checks the payload hashes/signatures without `ExecutionPolicy Bypass`. Both preserve the same user data and delegate updates/rollback to the Maintenance & Update Manager. ADR-0004 and Sprint 20 describe this future work; no installer is implemented here and existing Sprint 00-19 scopes are unchanged.
