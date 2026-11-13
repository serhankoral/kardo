# Sprint 02 — Security and authorization

- **Goal:** Enforce scope-aware permissions and approval policy independently of model output.
- **Dependencies:** Sprint 01.
- **Work:** READ/PROPOSE/EXECUTE/ADMIN/APPROVAL capabilities; scoped single-use approvals; audit events; path/process boundaries; secret redaction.
- **Files:** Backend security and authorization modules, API contracts, security tests, `docs/security.md`.
- **Tests:** Approval replay/expiry/scope; path traversal and symlinks; loopback/origin/auth rejection; subprocess argv and timeout; secret redaction.
- **Acceptance:** Unauthorized actions fail closed; approvals are scoped, expiring, single-use, and auditable.
- **Rollback:** Disable execution endpoints and revert policy code; retain audit records and user data.
