# ADR-0003: Authorized Windows build runner and signed release pipeline

- **Status:** Proposed (design requested 2026-11-14; no runner or signing service configured)
- **Scope:** Future build, setup.exe, and updater artifacts. No change to Sprint 01 source or security policy.

## Context

The local Rust 1.99.1 Cargo check generated Windows build-script executables for `serde_core` and `parking_lot_core`. Windows blocked launching them with Win32 error 4551 (`0x11C7`). CodeIntegrity/Operational recorded enforced event 3077, correlated event 3033, and event 3089 with `TotalSignatureCount=0`. The active policy was `VerifiedAndReputableDesktop` (`{0283ac0f-fff1-49ae-ada1-8a933130cad6}`, policy ID `27555.1000.240208`). Event data showed requested signing level 2 and validated level 1. `Get-AuthenticodeSignature` returned `NotSigned` for both generated build scripts.

This evidence identifies Windows Code Integrity/Application Control as the blocker, not a Cargo option. No applicable Cargo config or Rust build override was found. The current Tauri configuration still has `bundle.active=false`; `Kardo-Setup-x64.exe` has not been built. There is no Git remote, CI provider, production signing identity, or signing key configured.

## Decision

1. Keep local Windows policy intact. Local Cargo builds that launch unsigned build scripts are not an accepted release path on this machine.
2. Move Windows compile, test, and NSIS packaging to an authorized Windows CI/build runner. Prefer a fresh, disposable provider-hosted Windows VM when it satisfies Kardo's build requirements and policy. Use an organization-managed runner only when its owner provides a documented, approved build environment; do not use a developer workstation as a release runner.
3. Make runner preflight verify the pinned toolchain, MSVC/Windows SDK, WebView2 requirements, network/dependency lock state, and that a small representative Cargo build-script executable can run under the runner's existing policy. If the runner blocks it, stop and request a different already-authorized runner; do not alter policy or add allow rules.
4. Separate untrusted verification jobs from release signing. Pull-request jobs receive no signing credentials. A protected, reviewed release tag starts the signing job only after the exact source revision and test artifacts are approved.
5. Sign app executables, sidecars, required PE dependencies, and the final NSIS setup executable with an approved Authenticode identity and trusted timestamp. Keep private key material in an organization-approved signing service or hardware-backed store, never in the repo, runner image, or local workstation. Prefer short-lived workload identity (OIDC/federation) if the chosen CI and signing service support it.
6. Verify the completed package after signing: publisher identity, certificate chain, timestamp, signature status for every shipped executable, and SHA-256 hashes. Generate the release manifest/SBOM from the final signed bytes, then sign the manifest using an approved, separately managed manifest key. No invalid-signature or unsigned fallback is allowed.
7. Treat the signed, hash-verified `Kardo-Setup-x64.exe` and its manifest as the release input for the future Maintenance & Update Manager (ADR-0002). The updater rechecks signature, publisher, version, channel, compatibility, and final-file hash before activation.

## Windows runner evaluation

| Option | Assessment for Kardo |
|---|---|
| Current local Windows desktop | Blocked by `VerifiedAndReputableDesktop`; not suitable for running Cargo's unsigned generated build scripts. Keep the security policy unchanged. |
| Provider-hosted ephemeral Windows runner | Preferred first candidate. GitHub currently documents a `windows-2025` hosted runner and a fresh VM per hosted job; record the actual runner image from each log because labels/images evolve. It must still pass the policy preflight: a hosted label is not evidence that its Code Integrity policy accepts every Cargo build script. Private-repository minutes can be charged, and this workspace has no Git remote; provider/account/cost approval is still open. |
| Persistent self-hosted runner | Not preferred. Untrusted workflow code can persistently compromise it and access residual credentials. Consider only a narrowly scoped, organization-managed, disposable worker with no standing secrets and explicit owner authorization. |
| Clean Windows 11 acceptance VM | Required separately for installation, startup, migration, rollback, and signature acceptance. It is an acceptance environment, not the release signing key host. |

Tauri's Windows prerequisites are the Microsoft C++ Build Tools and WebView2; the runner image must be checked for both or use an explicitly versioned setup step. GitHub's security guidance distinguishes fresh hosted VMs from persistent self-hosted runners and warns that untrusted workflow code can compromise the latter. If a signing service is selected, workflow identity should use short-lived federation/OIDC instead of a long-lived secret where supported. Sources: [GitHub-hosted runner reference](https://docs.github.com/en/actions/reference/runners/github-hosted-runners), [GitHub Actions runner security](https://docs.github.com/en/actions/reference/security/secure-use), [Tauri Windows prerequisites](https://v2.tauri.app/start/prerequisites/), [GitHub OIDC](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-cloud-providers).

GitHub-hosted Windows is a candidate only if Kardo is later connected to an approved GitHub repository; Azure or another authorized CI provider may satisfy the same contract. The current workspace has no Git remote, and this ADR does not enable a provider or paid service.

## Setup.exe production and verification plan

For a protected release tag, the future pipeline will validate SemVer and lockfiles, run backend tests, TypeScript/Vite build checks, Cargo checks/tests, and a Tauri NSIS build on Windows. Tauri's documented Windows installer flow produces an NSIS setup executable; the signed release output must retain the installer name `Kardo-Setup-x64.exe`.

The pipeline inventories every PE file in the application payload, signs each required executable and the final setup executable, and verifies them with both Authenticode status checks and SignTool (`signtool verify /pa /all /v`). It rejects a missing, invalid, untrusted, wrong-publisher, expired/untimestamped (where timestamping is required), or changed-after-signing artifact. It computes SHA-256 only after signing, generates the manifest/SBOM/third-party notices for those exact bytes, and records runner image, toolchain, commit, build logs, hashes, and signature evidence. A clean Windows 11 test then checks per-user setup, upgrade, rollback, uninstall/data preservation, and signature behavior without changing App Control. Tauri documents Windows signing through certificate thumbprint/digest/timestamp configuration or a custom signing command; Sprint 16A must verify which path signs every packaged executable. Sources: [Tauri Windows installer](https://v2.tauri.app/distribute/windows-installer/), [Tauri Windows signing](https://v2.tauri.app/distribute/sign/windows/).

The present Tauri config's `bundle.active=false` is deliberately unchanged. Enabling bundling, adding certificate configuration, creating signing credentials, selecting CI, and producing setup.exe belong to the future implementation sprint and require their own approvals.

## Consequences

- Sprint 01 remains incomplete until Tauri checks and app startup/shutdown pass in an authorized build environment; this ADR does not relabel the local failure as a pass.
- The new runner work is placed in a new Sprint 16A before existing installer/distribution work. Existing Sprint 00-18 scopes are not edited.
- No CI account, Git remote, paid runner, policy exception, certificate, signature, commit, or push is created by this decision.

## Open decisions before implementation

- CI provider and authorized repository/remote; hosted runner image and cost approval.
- Which existing runner is authorized to execute Cargo build scripts under its current policy.
- Production Authenticode publisher, certificate custody, timestamp authority, and signing-service choice.
- Manifest signing key/custody/rotation and release tag approval rules.
- Whether Tauri's built-in signing configuration fully covers every packaged PE artifact or a custom signing command is required; verify against the selected Tauri version.
