# OmniRoute integration

## Current implementation boundary

KARDO's backend has a read-only loopback client for OmniRoute health and its OpenAI-compatible model catalog, plus profile validation and deterministic selection from discovered model metadata. Credentials are accepted in memory by the client; this module does not read global OmniRoute files, store tokens, manage the external process, mutate provider configuration, or call a model. No model IDs or reasoning levels are hard-coded.

The client requires an HTTP loopback URL. Health checks use the monitoring endpoint. Model discovery uses `/v1/models` with the documented catalog filters and an in-memory bearer key. A 401/403 is surfaced as `omniroute_auth_required`; the token and response body are not included in the error. Catalog metadata is authoritative: requested filters are not copied onto returned models. A profile can select only an ID present in the supplied catalog and only capabilities/reasoning levels explicitly returned for that model.

The four profiles are policy names, not provider model IDs. `kardo-default` requires tool calling; planner and consultant require advertised reasoning; `kardo-local` accepts only a discovered model owned by `ollama`. Selection is deterministic among configured preferences and does not use OmniRoute `--combo`.

## Environment evidence (2026-11-16)

- Installed OmniRoute CLI reports version 3.8.53. The official API reference consulted is the 3.8.54 release; verify compatibility before relying on newer fields.
- The local loopback health endpoint returned healthy and reported 3.8.53.
- An unauthenticated model catalog request returned HTTP 401. Therefore no live provider/model IDs were available to KARDO and no live route was claimed or tested.
- OmniRoute reported an existing database without a valid `STORAGE_ENCRYPTION_KEY`. The global OmniRoute database, environment and credentials were left untouched.
- No model inference or paid request was made.

## Remaining work

Add a user-facing credential flow backed by Windows Credential Manager/DPAPI before exposing catalog access in the desktop API. Add provider/account and quota-scope management only after verifying OmniRoute's supported management API and credentials. Keep health and catalog errors distinct, and never expose bearer keys to the WebView. Process lifecycle management must target only an instance KARDO owns; do not restart or reconfigure a pre-existing global service without an explicit ownership mechanism.

References:

- [OmniRoute API Reference (release/v3.8.54)](https://github.com/cheaper-inference/OmniRoute/blob/release/v3.8.54/docs/reference/API_REFERENCE.md)
- [OmniRoute User Guide (release/v3.8.54)](https://github.com/cheaper-inference/OmniRoute/blob/release/v3.8.54/docs/guides/USER_GUIDE.md)
