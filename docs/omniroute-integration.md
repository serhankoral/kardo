# OmniRoute integration

## Current implementation boundary

KARDO's backend uses OmniRoute loopback health and model-catalog endpoints, profile validation, and deterministic selection from discovered metadata. Sprint 16B also adds a bounded non-streaming completion call for the explicitly selected Consultant review; it does not route Codex Executor turns through OmniRoute. The desktop accepts a user-entered gateway credential through an authenticated local API; on Windows it is stored as a current-user DPAPI blob under the KARDO data directory. The key is decrypted only inside the selected backend adapter request and is never returned to the WebView, logged, or copied into task data. This integration does not read global OmniRoute files, manage or restart the external process, or mutate provider configuration. No model IDs or reasoning levels are hard-coded.

The client requires an HTTP loopback URL. Health checks use the monitoring endpoint. Model discovery uses `/v1/models` with the documented catalog filters and an in-memory bearer key. A 401/403 is surfaced as `omniroute_auth_required`; the token and response body are not included in the error. Catalog metadata is authoritative: requested filters are not copied onto returned models. A profile can select only an ID present in the supplied catalog and only capabilities/reasoning levels explicitly returned for that model.

The four profiles are policy names, not provider model IDs. `kardo-default` requires tool calling; planner and consultant require advertised reasoning; `kardo-local` accepts only a discovered model owned by `ollama`. Selection is deterministic among configured preferences and does not use OmniRoute `--combo`.

The authenticated desktop/backend surface exposes health, save/delete credential, model-catalog actions, and an explicit Consultant provider choice. The Consultant route resolves the saved `kardo-consultant` profile against the discovered catalog, submits one bounded non-streaming OpenAI-compatible chat completion with an idempotency key, validates the structured response, and persists redacted findings. The React form clears its credential field after a successful save and displays only non-secret status and discovered model metadata. The Rust supervisor proxies local requests using its per-run backend token; that token remains outside the WebView.

## Environment evidence (2026-11-16)

- Installed OmniRoute CLI reports version 3.8.53. The official API reference consulted is the 3.8.54 release; verify compatibility before relying on newer fields.
- The local loopback health endpoint returned healthy and reported 3.8.53.
- Before the KARDO credential was configured, an unauthenticated catalog request returned HTTP 401. After the user entered their credential in the KARDO panel, the authenticated catalog returned 708 models and the default profile resolved to `auto/best-coding`. This verified discovery/selection only; no model inference was issued.
- OmniRoute reported an existing database without a valid `STORAGE_ENCRYPTION_KEY`. The global OmniRoute database, environment and credentials were left untouched.
- No model inference or paid request was made in the initial Sprint 16 catalog verification.

## Sprint 16B Consultant route evidence

- Fixture tests exercise the completion request and verify that reported provider, actual model, request ID, route decision, token counts, and cost metadata are kept separate from estimates. Missing values remain UNKNOWN; a zero/unpriced cost is not treated as a known positive price.
- Provider-reported `cost_usd` is kept separate from `estimated_cost_usd`. When the actual provider is OpenAI, the model is an exact supported GPT-6 ID, both token counts are present, and input is within the standard short-context band, a versioned standard-tariff estimate is exposed in Planner/Consultant usage evidence and the desktop task UI.
- Source checked 2026-11-17: [OpenAI API pricing](https://developers.openai.com/api/docs/pricing). Standard USD / 1M input-output rates: GPT-6 Luna `$0.10 / $0.50`, GPT-6.1 Terra `$1 / $5`, GPT-6.1 Sol `$2 / $10`, GPT-6 Astra `$10 / $50`. Cached tokens, cache writes, tools, long context, regional uplift, and non-standard processing tiers are not estimated by this schedule.
- Per user direction, identified models without an applicable exact OpenAI GPT-6 rate receive a GPT-6 Luna-rate comparison benchmark, separately labeled as an estimate and never as their provider invoice. The gateway's reported charge remains actual cost. Local Ollama benchmark cost excludes electricity and hardware; its actual operating cost remains UNKNOWN.
- The complete backend fixture suite passed 104 tests. This proves parsing, validation, and persistence against the fixture only. A live provider completion and provider-side usage reconciliation have not been performed.
- The Codex App Server Executor still uses its existing Codex session path. OmniRoute health or catalog visibility does not prove inference availability or authorize routing a coding task to that model.

## Remaining work

Provider/account mutation and quota-scope management require separate verification against OmniRoute's supported management API and authorization. Process lifecycle management must target only an instance KARDO owns; do not restart or reconfigure a pre-existing global service without an explicit ownership mechanism. Live Consultant inference, live cost/usage reconciliation, and Executor model-group selection remain unverified/open. The Executor must not silently fall back to a Consultant route or a model lacking Codex tool/approval support.

References:

- [OmniRoute API Reference (release/v3.8.54)](https://github.com/cheaper-inference/OmniRoute/blob/release/v3.8.54/docs/reference/API_REFERENCE.md)
- [OmniRoute User Guide (release/v3.8.54)](https://github.com/cheaper-inference/OmniRoute/blob/release/v3.8.54/docs/guides/USER_GUIDE.md)
