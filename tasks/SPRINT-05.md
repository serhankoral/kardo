# Sprint 05 — OmniRoute and model routing

- **Status:** IN_PROGRESS

- **Goal:** Manage local OmniRoute health and route to verified model IDs with explicit profiles.
- **Dependencies:** Sprint 04.
- **Work:** Implement read-only loopback health/catalog adapter; keep credentials in memory; preserve OmniRoute catalog metadata; validate profile/model capability and reasoning support. Process lifecycle management, provider mutation and desktop credential UX remain pending until KARDO can safely identify/manage an owned service and securely store user credentials.
- **Files:** `apps/backend/kardo_backend/omniroute.py`, `apps/backend/tests/test_omniroute.py`, `docs/omniroute-integration.md`, `docs/token-policy.md`.
- **Tests:** Targeted fake-server coverage for service down/restart, localhost-only, unavailable model, API authorization errors, secret redaction, and model/profile capability validation. Live catalog returned 401, so production model discovery and live routing remain unverified.
- **Acceptance:** Deterministic selection is restricted to explicitly discovered IDs and explicitly advertised capability/reasoning metadata; no reliance on `--combo`. Sprint remains open until the credential flow, real catalog read, lifecycle ownership boundary, and integration acceptance are complete.
- **Rollback:** Disable OmniRoute management and keep Codex direct mode available if supported.
