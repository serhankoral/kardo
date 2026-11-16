# Maintenance & Update Manager

**Status:** Proposed architecture for future implementation. No updater code, release key, endpoint, or security policy is created by this document.

## Goals and boundaries

The Maintenance & Update Manager keeps Kardo's per-user installation supportable across application, backend, and database versions. It does not replace Codex app-server, edit the user's global Codex configuration, update user-managed services, or grant permissions. It runs without administrator rights and keeps application files separate from user data.

The proposed owner is a small Rust update coordinator in the Tauri supervisor, with backend support for quiescing work, reporting compatibility, taking consistent database backups, and applying versioned migrations. The webview requests actions over Tauri IPC; it does not download or launch executables itself. Update behavior remains explicit and auditable.

## Version model

- Kardo application releases use SemVer: `MAJOR.MINOR.PATCH`, with SemVer prerelease identifiers for opt-in preview channels. Stable installations do not silently move to prerelease versions or downgrade.
- Database schema versions remain independent, monotonically increasing integers. They are not inferred from the app's SemVer.
- The updater manifest has its own schema version. The updater rejects unknown required fields or unsupported manifest versions.
- A future release pipeline should derive package versions from one release tag/metadata source and validate that desktop, backend, and packaged runtime versions agree. `Cargo.lock`, `package-lock.json`, and Python lock data remain pinned inputs to that release.
- Every update record binds the source revision, app version, migration range, platform/architecture, artifact digest, and release channel.

## Update metadata and compatibility

Each release publishes a signed manifest containing at least:

- manifest schema version, product identifier, SemVer, channel, release timestamp, and changelog reference;
- minimum updater version, supported Windows builds and architecture, and required WebView2 capability;
- source revision, runtime/dependency inventory, SBOM reference, and required Codex app-server compatibility range where applicable;
- database schema range supported by the candidate, target migration version, and whether a backup is mandatory;
- artifact URL, exact byte length, SHA-256, Authenticode publisher identity, and detached manifest signature.

Before downloading, the manager checks that the release is newer for the selected channel, the updater understands its manifest, the OS/architecture/WebView2 requirements are met, and the database can migrate along the declared path. It checks the package's own bundled dependencies rather than installing developer tools or mutating global runtimes. Codex CLI and optional external services remain outside automatic updating unless a future sprint explicitly adds a separately approved managed-runtime contract.

## Trust and download pipeline

The proposed release path uses HTTPS from a configured official host allowlist, a detached manifest signature verified against a public key embedded in the trusted application, and Authenticode verification of Windows executables/installers against the expected publisher. SHA-256, byte length, product identity, version, and architecture must all match the signed manifest. No unsigned fallback is permitted.

Private signing material belongs in an authorized CI signing service or hardware-backed key store, never in this repository, developer machines, installers, or user data. Key rotation must be authenticated by a previously trusted key or shipped through a separately verified app release. The production signing identity, manifest key, host, and channel URLs are deliberately open decisions; no certificate or key is assumed here.

Downloads go into a per-user staging directory with restrictive ACLs and bounded disk use. Resume is allowed only for the same manifest/artifact identity and the final whole-file hash is always recomputed. The manager rejects redirects outside the host allowlist, path traversal, unexpected archive members, size mismatches, bad signatures, revoked/untrusted publishers, expired metadata, and downgrade attempts. It verifies before extraction, loading, or execution. Temporary files are removed only after a recorded success or a recoverable failure state.

## Transaction, backup, migration, and rollback

Keep releases in versioned per-user directories under `%LOCALAPPDATA%\\Kardo\\app\\versions\\<SemVer>`. A small stable launcher reads an atomically replaced active-version record and starts one version with fixed argument arrays. This avoids replacing a running executable and keeps the previous release available until the new one passes checks.

The future transaction is:

1. Check signed metadata and compatibility; display release notes and ask before installation or restart.
2. Download and verify into staging; reject the package without touching the active install if any check fails.
3. Quiesce Kardo task execution and stop the sidecar through its control channel. Acquire a per-user maintenance lock so a second updater or app instance cannot migrate the same database concurrently.
4. Create a consistent SQLite snapshot using SQLite's backup API while the app is quiescent. Do not copy only the main database file while WAL data may still be pending. Run `PRAGMA integrity_check`, record schema version and SHA-256, flush the backup, and retain it until the new release is committed.
5. Stage the versioned program files. Apply ordered, checksummed, transactional migrations with the existing migration ledger; never run model-generated or downloaded SQL outside the signed release.
6. Start the candidate in maintenance mode and verify backend health, SQLite integrity/WAL/schema state, migration checksums, Doctor output, and desktop-to-sidecar authentication. The normal task UI remains unavailable until these checks pass.
7. Atomically switch the active-version record, write the successful update history entry, then resume normal use. Keep the previous app version and verified backup for the configured rollback retention window.

On any failure before commit, stop the candidate, restore the prior active-version record, restore the pre-update database snapshot atomically, verify integrity, and restart the prior version. If recovery itself fails, preserve both versions and the snapshot, enter a repair-only state, and report the exact failure; never delete user data as a fallback. Migrations should follow expand/contract compatibility so an older app can be restarted safely during the rollback window. Destructive cleanup of old releases/backups is a separate, retention-governed maintenance operation.

## Update history and changelog

Maintain a queryable update history with start/end times, from/to SemVer, channel, result, source revision, artifact digest, migration range, backup identifier, and rollback reason. Store no tokens, credentials, project file contents, or unnecessary personal data. Keep a small append-only recovery journal outside the database transaction as well, so a database restore cannot erase evidence of a failed update. Diagnostics are redacted and user-readable.

Release notes are included in or cryptographically bound to the verified manifest. The app displays them before an update and stores the version/changelog reference after success. The update check sends only the minimum needed (installed app version, channel, platform/architecture); it never uploads workspace names, task content, memory, credentials, or Codex transcripts. Background checks and notifications are opt-in; manual checking is always available.

## Maintenance responsibilities

Maintenance operations use a dry-run/report phase for cleanup and integrity repair, are separate from installation, and never delete user data automatically. Backups are protected by per-user filesystem ACLs, versioned, integrity checked, and retained according to a documented user setting. Restore tests cover the SQLite database, WAL state, and versioned app pointer together.

## Proposed ownership

| Component | Responsibility |
|---|---|
| Tauri supervisor | UI IPC, update consent, candidate process lifecycle, atomic active-version switch, per-run backend secret handling |
| Update coordinator | Manifest/signature/hash/compatibility checks, HTTPS staging, transaction state and rollback decision |
| Backend maintenance API | Quiesce/resume, SQLite snapshot, migration ledger, health/integrity checks, update history projection |
| Release CI | Version consistency, tests, SBOM/licenses, artifact hashes, signed manifests and Authenticode artifacts |
| User data store | Durable task, memory, settings, backups, and update evidence; preserved across install, update, rollback, and default uninstall |

## Unresolved release decisions

- Approved official manifest/artifact host and stable/preview channel policy.
- Production Authenticode publisher and manifest-signing key, custody, revocation, and rotation procedure.
- Whether stable releases check manually only or offer an explicit opt-in scheduled check.
- Backup retention defaults, disk-space thresholds, and recovery-mode UX.
- Supported rollback window and whether any release may ever require a non-backward-compatible migration.

These decisions are release blockers for implementation of the manager, not permission to create signing material or change this machine's security settings.
