# KARDO

KARDO is a local-first Windows desktop platform for organizing AI-assisted software engineering work. Its desktop app is built with Tauri, Rust, React, and TypeScript; a local FastAPI/SQLite backend manages task state, orchestration, and usage records. Codex CLI/App Server is the primary execution engine, and OmniRoute provides the configured model gateway.

## Project status

Sprint 16A (Windows build and hosted CI) and Sprint 16B (AI prompt orchestration) are still in progress. Sprint 17 has not started. This repository is not a stable release, and no GitHub Release is published. Existing local installer evidence does not represent a signed or browser-downloaded package.

Current acceptance evidence and open items are tracked in [docs/progress.md](docs/progress.md), [Plan.md](Plan.md), and the [Sprint 16A](tasks/SPRINT-16A-WINDOWS-BUILD-RUNNER.md) and [Sprint 16B](tasks/SPRINT-16B-AI-PROMPT-ORCHESTRATOR.md) task records.

## Implemented foundations

- Tauri desktop shell with a React/TypeScript interface.
- Local FastAPI backend with SQLite persistence and loopback service binding.
- Codex App Server planning and executor integration, task lifecycle, cancellation, and declared-result validation.
- OmniRoute connection and model usage accounting; provider-reported charges are kept separate from comparison estimates.
- Versioned migrations, backend regression tests, and a Windows unsigned-installer workflow.

Integrations and acceptance evidence vary by feature. Consult the sprint records rather than treating every planned integration as production-ready.

## Requirements

- Windows 11 x64 and WebView2 for the desktop application.
- Source builds use the pinned tool versions and dependencies described in the repository, including Node.js/npm, Python, and the Rust MSVC toolchain.
- End-user installation will not require a system Python installation when using the packaged backend sidecar.

## Build from source

Follow the [Windows unsigned build guide](docs/installation/windows-unsigned-build.md). In brief, build and smoke-test the frozen backend, install locked frontend dependencies with `npm ci`, then build the Tauri NSIS installer. The hosted workflow is `.github/workflows/windows-unsigned-build.yml`.

There is currently no stable downloadable release in this repository. The local `dist/` directory is ignored and is not part of the source transfer. A successful local build is not proof of hosted CI, clean-profile installation, or SmartScreen/MOTW behavior.

## Security and data

- Keep credentials, `.env` files, databases, local Codex state, caches, build outputs, and machine-specific runtime data out of Git.
- Bind local services to loopback and never log API keys, OAuth tokens, or passwords.
- Default uninstall must preserve user data.
- The current installer is unsigned. Do not disable or bypass Windows security controls; record warnings or blocks as observed.

See [docs/security.md](docs/security.md) and [docs/testing.md](docs/testing.md).

## License

No license has been selected. Do not redistribute this code until the project owner adds licensing terms.
