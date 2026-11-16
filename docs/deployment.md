# Build and deployment

Development builds use pinned tool versions and may be run locally when the host security policy permits them. Do not install missing tools system-wide or change machine security policy without user approval. The current local Windows host blocks Cargo-generated unsigned build scripts under its `VerifiedAndReputableDesktop` Code Integrity policy; local policy remains unchanged. Proposed Sprint 16A moves release builds to an authorized Windows CI/build runner and separates untrusted tests from protected signing. Development builds remain distinct from release-signed builds.

Release automation must record source revision, dependency lock state, exact runner/toolchain image, artifact hashes, SBOM, third-party licenses, Authenticode verification, signed-manifest verification, and setup/installer acceptance. A runner that blocks a required build step is not bypassed; the release job stops and uses another already-authorized environment.

No installer has been built or published. Clean Windows 11 x64 install, offline install, rollback, upgrade, and uninstall acceptance remain mandatory release gates.

The final direct-distribution goal is both `Kardo-Setup-x64.exe` and `Install-Kardo.ps1` over one signed payload. The PowerShell entrypoint must not bypass execution policy or weaken endpoint protection. Dual-method implementation and Smart App Control-enabled acceptance are future Sprint 20 work; planning this requirement did not enable a provider, paid service, certificate, or release.

The final direct-distribution goal is both `Kardo-Setup-x64.exe` and `Install-Kardo.ps1` over one signed payload. `Install-Kardo.ps1` must not bypass PowerShell execution policy or weaken endpoint protection. Dual-method implementation and Smart App Control-enabled acceptance are future Sprint 20 work; no script, installer, provider, certificate, or service was enabled by planning this requirement.
