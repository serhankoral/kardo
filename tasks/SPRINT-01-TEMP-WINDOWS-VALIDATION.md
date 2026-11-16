# Sprint 01 - Temporary Windows build validation plan

- **Status:** Proposed only; do not execute until an authorized environment is identified.
- **Purpose:** Validate Sprint 01 on Windows without changing the local Smart App Control policy, pushing this repository, enabling a paid CI service, or implementing the permanent Sprint 16A Build Runner.
- **Scope boundary:** Compile and exercise the existing Sprint 01 backend/desktop integration. Do not create setup.exe, signing keys, update workflows, policy exceptions, or release automation. Sprint 16A remains the permanent runner/signing plan.

## Current options

| Option | Feasible now? | Cost | Risks and limits |
|---|---|---|---|
| This Windows workstation | No for Cargo/Tauri compile. It has the Rust 1.99.1 MSVC toolchain, MSVC Build Tools, SDK and WebView2, but `VerifiedAndReputableDesktop` blocks unsigned Cargo build scripts. | No new service charge | Cannot launch build scripts without changing or bypassing policy; prohibited. |
| GitHub-hosted `windows-2025` | Technically a candidate, but not actionable now: `git remote -v` is empty, no GitHub repository/provider has been selected, and pushing is prohibited. Private-repository runner use may consume included minutes and then be billed per minute. | Depends on repository visibility, plan, included minutes, and runtime; not approved or enabled | A fresh VM reduces persistence risk, but its App Control behavior must still be preflighted; the label alone does not prove unsigned build scripts can run. Source would need an authorized GitHub repository/workflow. |
| Existing authorized internal Windows CI runner | Preferred temporary route if the user/organization already has one that can accept this source snapshot without GitHub. | No new CI charge if already provisioned; staff/agent time remains | Runner owner must approve source access and attest the current policy permits Cargo build-script execution. Do not add an exception. |
| Existing authorized Windows 11 VM/workstation | Acceptable for a one-off if it is already available, its owner authorizes the work, and its existing policy allows the build. Source can be transferred through an approved local/organization channel without a Git push. | No new service charge if already available; transfer/setup effort | Not discovered in this workspace. Do not alter that machine's policy or install system-wide tools without its owner's approval. |
| New or persistent self-hosted runner | Not recommended for this temporary validation and not authorized. | Hardware/administration and ongoing maintenance | Persistent workspaces can retain untrusted code, credentials, and artifacts. This is the permanent Build Runner design problem assigned to Sprint 16A, not a shortcut for Sprint 01. |

GitHub's current documentation lists `windows-2025` and says hosted jobs run in fresh VMs; it also documents private-repository usage billing. GitHub warns that persistent self-hosted runners can be compromised by untrusted workflow code. Tauri's Windows requirements include MSVC C++ Build Tools and WebView2. Sources: [GitHub runner reference](https://docs.github.com/en/actions/reference/runners/github-hosted-runners), [runner security guidance](https://docs.github.com/en/actions/reference/security/secure-use), [Tauri prerequisites](https://v2.tauri.app/start/prerequisites/).

## Recommended temporary path

Use an already-authorized ephemeral Windows CI/build worker or an existing approved Windows 11 VM, without GitHub. The repository has no remote and no CI provider is configured, so the exact worker and approved source-transfer route must be supplied by the user or its owner before running anything. If no such environment exists, Sprint 01 remains blocked until one is authorized; do not substitute a new paid service or weaken the local policy.

The worker must use an isolated work directory and a verified snapshot of the current working tree. The current Sprint 01 changes are uncommitted: provenance for a temporary run must record HEAD `9004484`, the binary diff for tracked modifications, and a SHA-256 inventory of non-ignored untracked source files. Exclude ignored caches/build output. Transfer or create that snapshot only through a route explicitly authorized by the user and runner owner; no new commit or GitHub push is needed. The worker must have no standing release-signing credentials and must not modify local or runner App Control policy. Capture the runner image, tool versions, policy outcome, test logs, and artifact hashes. The process ends after verification; no runner is installed or retained by this plan.

## Toolchain preflight

Record exact versions before testing. The repository currently pins:

- Rust `1.99.1`, target `x86_64-pc-windows-msvc` (`rust-toolchain.toml`).
- Node.js `26.13.1`, npm `11.20.0` (`.nvmrc`, `apps/desktop/package.json`).
- Python `3.12.14` (`apps/backend/.python-version`).
- Tauri Rust/API `2.12.3`, Tauri CLI `2.12.2`, Vite `7.3.1`, React `19.3.1` (Cargo/npm lockfiles).

The local discovery baseline also found Visual Studio Build Tools 18, MSVC toolsets 14.52.37025 and 14.53.36930, and WebView2 Runtime 157.0.4341.46. A usable Windows SDK version was not confirmed on PATH. The local machine is not an acceptable compile host because its current policy blocks unsigned build-script launch.

The temporary worker preflight must report:

1. `rustc -Vv`, `cargo -V`, installed MSVC toolset version, Windows SDK version, and the `x86_64-pc-windows-msvc` target.
2. Node/npm and Python versions; confirm lockfiles are present and use locked installs (`npm ci`, `cargo --locked`, pinned Python requirements).
3. Tauri CLI/crate versions, NSIS availability only as a prerequisite check, and WebView2 Runtime version. The temporary Sprint 01 validation does not turn on the current `bundle.active=false` setting and does not build setup.exe.
4. A read-only check of Code Integrity/Application Control events and the runner owner’s statement that the environment is authorized for the planned build.

MSVC/Windows SDK versions are not yet pinned in the project; record the available versions for this temporary run. Sprint 16A must select and pin the permanent runner image/toolset rather than changing this sprint scope.

## Cargo build-script preflight

Before the full project check, create a disposable probe crate only inside the runner's temporary workspace. Its `build.rs` should write a known marker into `OUT_DIR`; `cargo check --locked` must execute it and the test must verify the marker. Then run the real `cargo check --locked` for `apps/desktop/src-tauri` and confirm both `serde_core` and `parking_lot_core` build scripts complete. Record versions and output. Do not copy previously blocked executables, sign them locally, or change policy. If the probe or actual check is blocked, stop and retain the matching 3077/3033/3089 event details; do not try a different execution method.

## Sprint 01 validation sequence

After toolchain and build-script preflight pass:

1. Run backend tests using the pinned Python environment; verify migration/WAL/API/Doctor/process lifecycle.
2. Run `npm ci` and `npm run build` for the pinned frontend.
3. Run Rust formatting, unit checks/tests, and Tauri development compilation using the pinned target.
4. In an authorized interactive Windows session, launch the Tauri app. Verify it starts the sidecar with a fresh per-run token, binds only to loopback, returns the authenticated health/schema result through Tauri IPC, and shuts the sidecar down when the app exits. Verify the token is absent from UI state, logs, and persisted files.
5. Capture exact commands, exit codes, runner identity, tool versions, integration observations, and failures in `docs/progress.md`. Any runner-side policy block is a failed preflight, not a passing test.

If the CI worker is headless and cannot provide an interactive desktop session, run the native startup/shutdown and WebView2 integration checks only on a separate already-authorized interactive Windows 11 VM. Do not claim simulated or API-only checks as native UI acceptance.

## Gates and limits

- No GitHub repository/remote, workflow, or push is created by this plan.
- No paid CI minutes or signing service is enabled.
- No local or runner security policy is changed; no exception or allowlist is added.
- No production signing identity, setup.exe, CI release job, or update workflow is used.
- The temporary validation is evidence for Sprint 01 only. Permanent CI, signing, provenance, setup.exe production, and release acceptance remain under ADR-0003 and Sprint 16A/Sprint 17.
