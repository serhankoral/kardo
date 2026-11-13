# Sprint 05 — OmniRoute and model routing

- **Goal:** Manage local OmniRoute health and route to verified model IDs with explicit profiles.
- **Dependencies:** Sprint 04.
- **Work:** Lifecycle/health/restart, provider/model availability, localhost binding, redacted failures; preserve original model catalog; discover metadata.
- **Files:** Provider adapter, model catalog/config module, tests, `docs/token-policy.md`.
- **Tests:** Service down/restart; localhost-only; unavailable model; API errors; secret redaction; model/profile capability validation.
- **Acceptance:** Routes only to discovered available IDs and supported reasoning levels; no reliance on unreliable `--combo` behavior.
- **Rollback:** Disable OmniRoute management and keep Codex direct mode available if supported.
