# ADR-0002: Per-user maintenance and update manager

- **Status:** Proposed (future implementation)
- **Date:** 2026-11-14
- **Scope:** Application lifecycle and update design only; Sprint 01 work remains independent and unchanged.

## Context

Kardo targets a per-user Windows install under `%LOCALAPPDATA%\\Kardo`, preserves user data, bundles a pinned FastAPI sidecar, and has explicit release gates for hashes, signatures, rollback, and data-preserving uninstall. SQLite uses versioned migrations, WAL, and a checksummed migration ledger. The project currently assumes no production signing certificate and has no updater implementation.

Replacing a running Windows executable or migrating a live database in place would make a failed update difficult to recover. HTTPS alone also does not prove that a downloaded artifact belongs to the expected Kardo publisher.

## Decision

Design a future Maintenance & Update Manager as a per-user transaction coordinator. Keep releases in versioned directories, activate them through an atomic launcher pointer, verify signed release metadata and Authenticode artifacts before use, check OS/dependency/schema compatibility, take a verified SQLite backup before migration, run post-update health checks, and automatically restore the previous active version plus database snapshot if the candidate fails before commit.

Use SemVer for application releases, independent monotonic integers for database schema, and a versioned signed manifest format. Keep user data, global Codex configuration, and user-managed services outside automatic update scope. Require user consent before installation/restart; never bypass Windows Application Control or other platform security policy.

## Consequences

- A separate future sprint must implement and test the coordinator, manifest verification, secure download, database snapshot/restore, migration orchestration, rollback, and history.
- Release CI needs an approved key/certificate custody and rotation design. No production key or certificate is created by this decision.
- Update acceptance needs interruption, tampering, compatibility, rollback, and clean Windows tests before the manager can ship.
- Existing Sprint 00–18 definitions remain unchanged. The proposed implementation work is assigned to new Sprint 19 after the existing installer and clean Windows acceptance work.

## Alternatives considered

- **Replace files in place:** Rejected because Windows file locking and partial replacement make recovery less reliable.
- **Trust HTTPS without artifact signatures:** Rejected because transport security alone does not verify publisher identity or protect mirrored/cached artifacts.
- **Run downloaded migration scripts directly:** Rejected because data changes must be versioned, checksummed, reviewed, and rollback-aware.
- **Install updates as administrator:** Rejected because Kardo's target is per-user and should not require elevated privileges.

## Open decisions

Release host/channel, production signing identity, manifest key rotation, backup retention, and scheduled-check defaults remain open and require an explicit decision before implementation.
