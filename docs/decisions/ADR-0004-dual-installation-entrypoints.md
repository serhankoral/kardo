# ADR-0004: Two installation entrypoints, one signed Kardo payload

- **Status:** Proposed (distribution design requested 2026-11-14; no installer or script implemented)
- **Scope:** Future per-user Kardo distribution. Existing Sprint 01 source and Sprint 00-19 scopes are not changed by this decision.

## Context

The product target now includes both `Kardo-Setup-x64.exe` and `Install-Kardo.ps1`. They must install and maintain the same application bits, protect user data, verify release integrity, and work on Smart App Control-enabled Windows 11 without bypasses. ADR-0003 defines an authorized Windows build/signing lane. ADR-0002 defines the version, update, backup, migration, and rollback transaction.

The project has no selected license, Git remote, production signing identity, release host, or CI provider. The existing NSIS configuration is inactive; neither delivery artifact has been produced.

## Decision

1. Release CI produces one canonical, versioned, signed Kardo application payload and signed release manifest from a single locked source revision. The EXE and PowerShell entrypoints must not build different binaries or resolve dependencies independently.
2. `Kardo-Setup-x64.exe` remains the interactive, per-user NSIS entrypoint. `Install-Kardo.ps1` is a non-admin command-line entrypoint that performs OS/architecture/WebView2/disk and version checks, verifies its own trusted Authenticode signature and the signed payload's publisher/hash/manifest, then hands install/update/uninstall operations to the shared signed installer/update core. If sharing the core is infeasible, Sprint 20 must prove that both frontends apply the same signed file manifest and transaction rules.
3. Both entrypoints install to the same per-user versioned application directory and use the same active-version pointer, user data location, migration engine, update history, backup, and rollback behavior. User data is preserved by default, including on uninstall.
4. The PowerShell path must never use `-ExecutionPolicy Bypass`, change execution policy, weaken App Control, or elevate. The script itself and every executable helper/payload must be signed by the approved publisher. The installer verifies SHA-256 and signatures before extraction or execution, checks SemVer/OS/runtime/dependency compatibility, and writes a redacted install/update/remove report.
5. Both entrypoints delegate update and rollback transactions to the Maintenance & Update Manager (ADR-0002); installer-specific logic is limited to bootstrap, initial install, and explicit removal.
6. A clean Windows 11 acceptance environment with Smart App Control enabled verifies both methods. Any unsigned or untrusted artifact is a hard failure; there is no bypass path.

## Distribution/signature options researched

| Option | Cost/eligibility | Fit for the two requested methods |
|---|---|---|
| Self-signed certificate | Free, but Microsoft documents it for development/testing or managed enterprise trust; it blocks public users by default. | Not suitable for public `setup.exe` or PowerShell distribution under Smart App Control. |
| Microsoft Store re-signing | Free signing for Store-distributed MSIX/AppX. The Store does not re-sign MSI/EXE installers; those still require publisher Authenticode signing. | A possible additional Store/MSIX channel, not a substitute for the requested NSIS EXE plus PS1 pair. |
| SignPath Foundation free OSS signing | Requires an already released project under an OSI-approved license, no commercial dual licensing or proprietary components, maintainer/reviewer/approver roles, and manual release approval. | Not currently eligible: Kardo's license is unselected and no release exists. Re-evaluate only after an explicit open-source/license decision. |
| Microsoft Azure Artifact Signing | Managed trusted signing. Microsoft currently lists an approximate $9.99/month base price, with geographic eligibility limits; new publisher reputation may still take time. | Candidate only if the publisher's identity, region, budget, and service use are approved; it is not a free path. |
| GitHub Releases | Release assets are downloadable by repository readers; release files are tied to repository tags. Hosting does not itself code-sign files. | Could host the signed payload if a repository and public/private distribution decision are approved. There is currently no Git remote and no release/push is authorized. |
| Public-trust OV certificate from a CA | Paid identity validation and protected key custody; reputation for newly signed artifacts can still build over time. | Candidate for direct distribution if approved; never store the private key in the repository or workstation. |

No free option currently satisfies trusted direct distribution of both the NSIS EXE and signed PowerShell installer. Store signing is free but applies to MSIX/AppX Store submissions. A free OSS signing program is conditional on licensing eligibility, which is unresolved. GitHub Releases can distribute tagged release assets, but requires an approved repository/release and does not code-sign them. Sources: [Microsoft Windows code-signing options](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/code-signing-options), [SignPath Foundation OSS eligibility](https://signpath.org/terms), [GitHub releases](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases), [Artifact Signing pricing](https://azure.microsoft.com/en-us/pricing/details/artifact-signing/).

## Consequences and open decisions

- Add Sprint 20 after the existing installer, clean Windows acceptance, Build Runner, and Maintenance & Update Manager prerequisites. Existing Sprint 00-19 scopes remain unchanged.
- Select the license, release host, signer and key custody, update channel, and any paid service before implementation. No provider or distribution route is selected here.
- If no trusted signing route is approved, public direct distribution is blocked; do not ship unsigned installers or ask users to bypass Windows protections.
