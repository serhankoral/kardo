# Sprint 09 — Local agent

- **Goal:** Provide optional local classification and lightweight processing through verified Ollama/Qwen availability.
- **Dependencies:** Sprint 05, Sprint 07.
- **Work:** Local provider health; model availability checks; explicit offline/local routing; result limits.
- **Files:** Local provider adapter, configuration/UI hooks, tests/docs.
- **Tests:** Ollama missing/down; Qwen unavailable; timeout; bounded output; no cloud fallback on local errors.
- **Acceptance:** Local role degrades clearly without requiring Ollama and never silently sends local-only work elsewhere.
- **Rollback:** Disable local role; keep task contents and settings.
