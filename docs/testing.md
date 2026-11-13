# Testing strategy

Each sprint owns focused checks and records the exact command, environment, result, and limitations in `docs/progress.md`. Planned coverage includes migrations, lifecycle/recovery/deduplication, app-server protocol/session resume/approval, model routing and budgets, memory retrieval/maintenance, security boundaries, desktop flows, and installer behavior.

Release acceptance requires clean Windows 11 x64 environments without development tools. Online/offline installation, missing WebView2 and optional tools, failed downloads, rollback, first-run setup, OAuth performed by the user, task execution/resume, memory round-trip, and data-preserving uninstall must be tested. Do not mark unrun checks successful.
