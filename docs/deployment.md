# Build and deployment

Builds are local and reproducible from pinned tool versions. Do not install missing tools system-wide or change machine security policy without user approval. Development builds are distinct from release-signed builds. Release automation must record source revision, dependency lock state, artifact hashes, SBOM, third-party licenses, and installer verification.

No installer has been built or published. Clean Windows 11 x64 install, offline install, rollback, upgrade, and uninstall acceptance remain mandatory release gates.
