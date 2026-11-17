# Gemini Notebook integration

KARDO offers an optional read-only connector to the official Gemini Notebook API. The connector uses the user's Google OAuth consent through the system browser and PKCE. It requests only `https://www.googleapis.com/auth/notebook.readonly`, stores the refresh token in a current-user DPAPI-protected credential file, and lists notebooks only after an explicit user action. It does not use API keys, browser-session scraping, ADC, a service account, or private endpoints. No notebook/source create or update operation is exposed.

## User setup

1. In the Google Cloud Console, select a user-owned project, enable `notebook.googleapis.com`, configure the OAuth consent screen, and create a Desktop OAuth client.
2. In KARDO, save that client's ID. The client ID is not a secret; OAuth tokens remain in DPAPI storage.
3. Select **Connect Google account**. KARDO opens the official Google authorization URL in the system browser with PKCE and the read-only scope. The user completes Google authentication and consent there.
4. Return to KARDO, check the connection, then choose **List notebooks**.

The callback listener is the existing backend on `127.0.0.1`; state is single-use and expires after five minutes. Uvicorn access logging is disabled so authorization codes in the OAuth redirect query are not recorded. The callback route has no KARDO bearer token but is loopback/Host constrained and requires the pending OAuth state. Refresh tokens are not returned to the WebView, API response, task records, or logs.

## Current boundaries

- The Google API is in Early Access Public Preview and supports personal Google accounts only; Workspace accounts are not supported during preview.
- A user-owned Cloud project, enabled API, consent screen, and Desktop OAuth client are external prerequisites. KARDO does not create these resources or use global `gcloud` credentials.
- No live Google sign-in or Notebook API request has been performed in this implementation. OAuth URL/PKCE, token exchange/refresh, API listing, missing/expired credentials, disable, authenticated API, and UI default state are covered with fixtures and local checks.
- OAuth grant and disconnect are explicit user actions. Disconnect uses a second confirmation and removes the DPAPI token and client ID.
- The core app remains usable when the connector is unconfigured or unavailable.

## API shape

- `GET /api/notebook/status`
- `PUT /api/notebook/oauth-client`
- `POST /api/notebook/oauth/start`
- `GET /api/notebook/oauth/callback` (loopback-only OAuth redirect; state checked)
- `GET /api/notebook/notebooks` (read-only, paginated)
- `DELETE /api/notebook/connection`

No database migration is needed; the non-secret OAuth client ID uses the existing `app_settings` table.

## Official references

- Gemini Notebook API overview: https://developers.google.com/notebook/docs
- Authentication and scopes: https://developers.google.com/notebook/docs/authentication
- Notebook list REST method: https://developers.google.com/notebook/reference/rest/v1/notebooks/list
- Google desktop OAuth and PKCE: https://developers.google.com/identity/protocols/oauth2/native-app
