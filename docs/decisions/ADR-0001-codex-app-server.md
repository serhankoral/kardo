# ADR-0001: Codex app-server is the execution engine

- Status: Accepted (user-directed)
- Date: 2026-11-13

## Decision

Codex CLI and its supported app-server/SDK integration are Kardo's primary AI execution engine. Kardo remains the central orchestration layer for tasks, authorization, routing, memory, and budgets.

## Consequences

Kardo must verify the installed Codex version and protocol before use. It will not replace the Codex agent loop, tool execution, sessions, or approval mechanisms, and will not parse terminal TUI output. Adapter behavior is isolated behind a protocol contract and tested with fixtures plus real local capability checks when available.
