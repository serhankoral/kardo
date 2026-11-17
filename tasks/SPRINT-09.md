# Sprint 09 — Local agent

- **Status:** COMPLETED (2026-11-16)
- **Goal:** Provide optional local classification and lightweight processing through verified Ollama/Qwen availability.
- **Dependencies:** Sprint 05, Sprint 07.
- **Work:** Local provider health; model availability checks; explicit offline/local routing; result limits.
- **Files:** Local provider adapter, configuration/UI hooks, tests/docs.
- **Tests:** Ollama missing/down; Qwen unavailable; timeout; bounded output; no cloud fallback on local errors.
- **Validation:** 5 local adapter/API tests passed; full backend suite 57 passed, 0 failures; React/Vite production build passed; `cargo check --locked` passed. Live read-only check found Ollama 0.40.16 and `qwen2.5:1.5b`; one explicitly local 16-token generation returned exactly `KARDO_LOCAL_OK` (6 reported output tokens, not truncated). No OmniRoute/provider inference was used.
- **Acceptance:** PASS. Ollama is optional; unavailable service/model and timeout are visible errors. The endpoint enforces loopback HTTP, model presence, prompt/output bounds, and does not implement cloud fallback. The desktop requires an explicit “Run locally” action.
- **Rollback:** Disable local role; keep task contents and settings.
