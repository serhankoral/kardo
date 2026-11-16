# Sprint 02 — Security and authorization

- **Status:** COMPLETED (2026-11-16)

- **Goal:** Enforce scope-aware permissions and approval policy independently of model output.
- **Dependencies:** Sprint 01.
- **Work:** READ/PROPOSE/EXECUTE/ADMIN/APPROVAL capabilities; scoped single-use approvals; audit events; path/process boundaries; secret redaction.
- **Files:** Backend security and authorization modules, API contracts, security tests, `docs/security.md`.
- **Tests:** Approval replay/expiry/scope; path traversal and symlinks; loopback/origin/auth rejection; subprocess argv and timeout; secret redaction.
- **Acceptance:** Unauthorized actions fail closed; approvals are scoped, expiring, single-use, and auditable.
- **Rollback:** Disable execution endpoints and revert policy code; retain audit records and user data.

## Completion evidence

- `apps/backend/kardo_backend/security.py` implements deny-by-default capability checks, user-issued EXECUTE/ADMIN approvals bound to a canonical action digest, expiry (maximum 600 seconds), atomic single-use consumption, revocation, sanitized audit records, workspace path resolution, process allowlisting/argv/timeout/environment boundaries, and secret redaction.
- `0003_security_authorization.sql` adds approval and audit tables. The migrator executes complete statements inside its existing exclusive transaction, preserving atomic upgrades.
- The local HTTP boundary rejects non-loopback peers, unlisted/duplicate origins, malformed or non-loopback Host values; existing bearer authentication and explicit CORS remain in force.
- `apps/backend/.venv/Scripts/python.exe -m unittest discover -s tests -v`: **16 tests passed**, 0 failed, 0 skipped (2026-11-16).
- Coverage includes approval scope/replay/expiry/revocation, audit redaction, malformed actions, traversal and directory-junction escape, loopback/origin/Host/auth rejection, argv injection resistance, process timeout/environment, migration upgrade/data preservation, and backend graceful shutdown.

## Scope boundary

The authorization and process-boundary primitives are implemented and tested. No task execution endpoint or desktop approval UI exists yet; Sprint 03/04 must call these primitives before any task execution is exposed. This sprint does not claim end-to-end task authorization through the desktop.
