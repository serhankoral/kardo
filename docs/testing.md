# Testing strategy

Each sprint owns focused checks and records the exact command, environment, result, and limitations in `docs/progress.md`. Planned coverage includes migrations, lifecycle/recovery/deduplication, app-server protocol/session resume/approval, model routing and budgets, memory retrieval/maintenance, security boundaries, desktop flows, and installer behavior.

Release acceptance requires clean Windows 11 x64 environments without development tools. Online/offline installation, missing WebView2 and optional tools, failed downloads, rollback, first-run setup, OAuth performed by the user, task execution/resume, memory round-trip, and data-preserving uninstall must be tested. Do not mark unrun checks successful.

## Sprint 16 integration and local load baseline (2026-11-16)

Environment: Windows 11 x64; Python 3.12.14 from `apps/backend/.venv`; Node 26.13.1; npm 11.20.0; Cargo toolchain pinned by the repository. All benchmark data uses a temporary SQLite database and is deleted with its temporary directory.

Reproduce from the repository root:

```powershell
cd apps/backend
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe benchmarks\sprint16_local_load.py
.\.venv\Scripts\python.exe -m pip check
cd ..\desktop
npm ci
npm run build
npm audit
cd src-tauri
cargo check --locked
cargo audit
```

Results: backend suite **89 passed**; the Sprint 16 API integration test creates and completes a task through the authenticated API with an exact one-use execution approval, saves/searches project-scoped memory in the same temporary database, checks the ordered task event log, and confirms remote Mem0 search is denied without consent. Existing suite coverage separately exercises Codex protocol/session resume, routing, approval replay protection, recovery, and concurrency; the integration fixture does not issue a live Codex/provider request.

Load baseline: 4 concurrent workers, 100 iterations each performing task create plus memory save/search; p95 combined operation **163.312 ms**, total **2.122 s**, Python `tracemalloc` peak **310,634 bytes**. Explicit generous regression budgets: p95 ≤1,000 ms, total ≤60 s, traced Python allocations ≤64 MiB. This is a local service baseline, not a production capacity claim or whole-process RSS measurement.

Dependency checks: `pip check` found no broken requirements; npm audit found **0 vulnerabilities** after the exact Vite 7.3.8 and compatible esbuild 0.28.2 lock update. `cargo check --locked` passed. RustSec `cargo-audit 0.23.0` scanned all **445 Cargo.lock dependencies** and exited 0 with two allowed warnings: `glib 0.18.5` unsound iterator advisory and unmaintained `proc-macro-error 1.0.4` (no fixed upgrade available). Both are in the GTK/Linux target graph; `cargo tree --locked --target x86_64-pc-windows-msvc -i glib` and the corresponding proc-macro query returned no Windows-target dependency. These remain disclosed cross-platform warnings and are not a claim that the complete lock has zero advisories. `cargo tree --locked -d` also showed expected duplicate transitive versions, not a security verdict. The first system-Python unittest command failed at import because it did not contain project dependencies; rerunning the same suite with the project `.venv` passed. That environment-selection failure is not hidden.

Not covered by this sprint's local checks: real authenticated Codex task execution, desktop approval grants, live Mem0/Gemini accounts, clean-VM installation, and signed release artifacts. They remain separate release gates and are listed in the threat-model risk register.
