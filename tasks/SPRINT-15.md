# Sprint 15 — NotebookLM and other integrations

- **Status:** COMPLETED (2026-11-16; optional connector contract and UI verified; live Google OAuth remains NOT TESTED).

- **Goal:** Add only officially supported, documented optional integrations.
- **Dependencies:** Sprint 02, Sprint 10, Sprint 14.
- **Work:** Verify current official integration method and licensing; capability detection; user-controlled authentication.
- **Files:** Connector modules, docs, tests, UI settings.
- **Tests:** Unsupported/no API path; auth missing/expired; data boundary and redaction; disable integration.
- **Acceptance:** PASS. Official OAuth with PKCE and read-only scope only; no private API, API key, ADC, service account, or browser-session automation. Missing/expired authorization fails closed and the core app works unconfigured. Notebook listing is explicit and read-only.
- **Rollback:** Remove connector configuration and disable module without affecting core data.

## Verified integration finding (2026-11-16)

- NotebookLM is now documented as the Gemini Notebook API. The official REST API supports notebook/source CRUD; a remote MCP endpoint also exists. Both are in Early Access Public Preview. During preview, personal Google accounts are supported; Google Workspace accounts are not.
- Authentication is OAuth 2.0 only; API keys are not accepted. The narrow read-only scope is `https://www.googleapis.com/auth/notebook.readonly`; writes require `https://www.googleapis.com/auth/notebook`.
- A Google Cloud project must enable `notebook.googleapis.com`, configure the consent screen, and create a Desktop OAuth client. Google states OAuth clients cannot be created/modified programmatically and require explicit Cloud Console terms/configuration. Desktop apps are public clients; official guidance recommends PKCE and the system browser with a loopback redirect.
- The setup also requires a personal Google account to have signed in to Gemini Notebook at least once. The user must supply/select the Google Cloud project and create the Desktop OAuth client. No `gcloud` ADC login, global credential change, browser login, OAuth consent, API request, or Notebook/source creation was performed.
- Do not use a service account or API key as a substitute for user OAuth. A follow-up can implement the optional client once a user-owned OAuth Desktop client ID and project ID are available; request only the read-only scope for initial catalog/list features, then request write scope only when adding sources is explicitly used.
- Sources: [Gemini Notebook API](https://developers.google.com/notebook/docs), [Authentication](https://developers.google.com/notebook/docs/authentication), [Desktop OAuth with PKCE](https://developers.google.com/identity/protocols/oauth2/native-app), [Preview rate limits](https://developers.google.com/notebook/docs/rate-limits).
- **Pre-implementation status:** no connector code or account credentials were available; API contract and live account access had not been tested. The implementation and fixture validation below supersede this earlier note; live Google account access remains untested.

## Implementation and verification (2026-11-16)

- Added the optional Gemini Notebook REST connector using the existing pinned `httpx` dependency. The desktop OAuth flow uses an exact loopback callback, random one-use state, S256 PKCE, offline access and only `notebook.readonly`. The refresh token is DPAPI-protected; the client ID uses the existing local app settings table. The API exposes status, configure, OAuth start/callback, paginated notebook listing, and disconnect. No API key, global ADC, user password, browser cookie, write scope, or source mutation is used.
- The user starts OAuth from the UI; the system browser is opened only after that explicit click. Callback access logs are disabled in the backend server. Disconnect requires a UI confirmation. The UI shows the unconfigured state and disables connect/list until setup/authorization is present.
- Focused Gemini Notebook tests: 3 passed, 0 failed. Backend full suite: 88 passed, 0 failed. `cargo check --locked` PASS. `npm run build` PASS. Real Tauri UI shows `Not configured` and disabled connect/list actions. No browser OAuth or Google API call was made.
- Live Google authorization and API access remain NOT TESTED because the user-owned Cloud project/client ID and account consent are not available. This is an optional integration prerequisite, not a core-app blocker.
