# Kardo

Kardo is a local-first Windows agent orchestration desktop application. Codex CLI and its supported app-server protocol are the primary AI execution engine; Kardo owns task orchestration, policy, persistence, routing, and user experience.

## Project status

The repository is at Sprint 00. See [docs/progress.md](docs/progress.md) for verified progress and [docs/architecture.md](docs/architecture.md) for binding architecture decisions. Nothing in this repository is a release build yet.

## Development prerequisites

Use pinned versions recorded by each module before building. System-wide installation is not part of the local build workflow. Current machine discovery is recorded in `docs/progress.md`; missing prerequisites must be reported before attempting system changes.

## Project layout

- `apps/desktop`: Tauri 2, React, TypeScript
- `apps/backend`: Python FastAPI service and SQLite persistence
- `docs`: architecture, security, operations, and decisions
- `tasks`: sprint scope, dependencies, checks, acceptance, and rollback
- `scripts`: reproducible local build and release tooling

## Security and data

Kardo must keep its backend on loopback, use an app-specific `CODEX_HOME`, keep application data separate from program files, and preserve user data when uninstalling. See [docs/security.md](docs/security.md).

## License

Project license is not yet selected. Third-party notices must be generated from pinned dependencies before distribution.
