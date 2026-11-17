# Sprint 16 — Integration, security, performance

- **Status:** COMPLETED (2026-11-16; acceptance evidence below; two disclosed RustSec warnings are outside the Windows x64 target graph).

- **Goal:** Validate cross-module behavior and close release-critical security/performance defects.
- **Dependencies:** Sprint 02–15.
- **Work:** End-to-end workflows, concurrency review, load/resource measurements, threat-model updates.
- **Files:** Integration/security tests, benchmarks, `docs/testing.md`, progress evidence.
- **Tests:** Critical suite across task/session/memory/approval/routing/recovery; load and resource budgets; dependency/security audit.
- **Acceptance:** Critical checks pass with reproducible evidence; unresolved risks are explicit and release-blocking status assigned.
- **Rollback:** Disable affected capability; keep data backward-compatible and recoverable.

## Evidence collected (2026-11-16)

- Added `apps/backend/tests/test_sprint16_integration.py`: authenticated task creation, project-scoped memory save/search, exact user-issued single-use execution approval, task completion, ordered event history, and remote Mem0 rejection without consent, all against one temporary database.
- `.venv\Scripts\python.exe -m unittest discover -s tests -v`: **89 passed, 0 failed**.
- `benchmarks\sprint16_local_load.py`: four workers, 100 task+memory operations; p95 163.312 ms, total 2.122 s, Python `tracemalloc` peak 310,634 bytes. Budgets: p95 ≤1,000 ms, total ≤60 s, Python allocations ≤64 MiB; PASS. This does not measure process RSS or establish production capacity.
- `.venv\Scripts\python.exe -m pip check`: no broken requirements.
- `npm ci` synchronized the lockfile; Vite 7.3.8 and esbuild 0.28.2 installed. `npm run build`: PASS. `npm audit`: 0 vulnerabilities. The initial build before `npm ci` still used stale Vite 7.3.1; it was rerun after installation and the actual build reports Vite 7.3.8.
- `cargo check --locked`: PASS; `cargo tree --locked -d` inspected duplicate transitive versions. User-local RustSec `cargo-audit 0.23.0 audit` scanned 445 locked crates and exited 0 with two allowed warnings: `glib 0.18.5` unsoundness and unmaintained `proc-macro-error 1.0.4`. Dependency-graph checks show both are GTK/Linux-only and absent from `x86_64-pc-windows-msvc`. No app dependency was added; warnings remain release limitations for other OS targets.
- One initial `python -m unittest` call used system Python 3.13 and failed to import modules because dependencies were absent. The project Python 3.12.14 `.venv` run passed; this environment selection failure is retained in the report.
- Threat-model release blockers are listed in `docs/security.md`: real task-to-Codex workflow (Sprint 16B), desktop approval grants, and signed/clean Windows installer acceptance. Optional live Gemini/Mem0 accounts and WSL on this host are explicit limitations, not represented as tested.

## Completion gate

PASS for Sprint 16's stated local integration, concurrency, performance, and dependency/security checks. All unresolved release risks are explicitly assigned in `docs/security.md`. Real Codex task execution, the desktop approval grant flow, and signed/clean Windows installation are explicitly assigned to their dependent sprints and remain release-blocking; they are not misreported as Sprint 16 test passes.
