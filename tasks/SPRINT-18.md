# Sprint 18 — Clean Windows acceptance and final release

- **Status:** IN_PROGRESS (2026-11-18).

- **Goal:** Test actual clean Windows 11 x64 installation and end-to-end operation, then report release readiness.
- **Dependencies:** Sprint 17.
- **Work:** Online/offline install matrix, first-run setup, user OAuth, real configured provider, task/resume, memory, upgrade, uninstall/data preservation.
- **Files:** Test reports, known limitations, final release manifest and artifacts.
- **Tests:** Full user-provided matrix on clean VM(s), recording evidence and failures without simulation being presented as real execution.
- **Acceptance:** Every required release criterion has evidence; blocked cases are documented and product is not called complete.
- **Rollback:** Stop distribution, retain test evidence, restore prior signed release if available, preserve user data.

## Initial evidence audit - 2026-11-18

Sprint 17 is COMPLETED; its test-only unsigned installer and security evidence are recorded in `tasks/SPRINT-17.md`. Sprint 18 is active, but this initial audit does not claim final release readiness.

| Required area | Status | Current evidence / next action |
|---|---|---|
| Clean Windows 11 x64 installation and first-run UI/backend | PASS (test-only package) | Reuse `docs/evidence/sprint-17/sandbox-clean-20261117/final-clean-lifecycle.txt` and GUI screenshot for that exact candidate; repeat only if the final release candidate changes. |
| Online/offline installer matrix | UNKNOWN | Existing test covers one online-like local install, not a verified offline prerequisite matrix. Define and run supported cases on clean Windows. |
| User OAuth | NOT TESTED | No user-owned OAuth authorization was performed. Exercise only a supported flow with user-controlled credentials. |
| OmniRoute provider/API-key/OAuth management from KARDO Settings | FAIL (missing feature) | Static audit confirms Settings accepts only an OmniRoute inference gateway credential; it cannot create/manage upstream provider accounts or initiate OmniRoute provider OAuth, and does not call `/api/providers` or `/api/oauth/...`. The separate Gemini Notebook OAuth connector is unrelated. |
| Automatic transfer of upstream provider credentials into OmniRoute | FAIL (missing feature) | No provider-management credential store or API bridge exists in KARDO. The gateway inference credential is DPAPI-protected and is not forwarded to management APIs. |
| Real configured provider request | NOT TESTED | No live provider inference is evidenced in this final Windows acceptance. Do not use paid service or credentials without explicit user configuration. |
| Task execution and resume in installed app | UNKNOWN | Existing Sprint 16B GUI workflow is PASS in its scope; installed-build task/resume end-to-end needs distinct evidence. |
| Memory persistence in installed app | UNKNOWN | Verify persisted memory across restart using non-sensitive test data. |
| Upgrade and uninstall/data preservation | PASS (historical test package) | Sprint 17 historical 0.1.0→0.1.1 upgrade, rollback, repair and uninstall evidence is recorded; repeat only if candidate/persistence contract changes. |
| Latest main Hosted CI unsigned build and artifact identity | PASS (build artifact only) | Run `44178302166` succeeded on source HEAD `d946b9954e2940ab065365db31089319b0b836c9`. Downloaded artifact `14371807608`; EXE 19,785,632 bytes, SHA-256 `C8FDB9450B73F0C6118056275F2CFB590D06AC60FC01581941A24842453A2955`, `NotSigned`. Manifest source tree digest `77574e08c36bbb861b934450129a70c722a84adc51ea53c6d7491c1778c803bb`; generated Tauri schema files are the only dirty paths. Host artifact matches manifest; evidence in `docs/evidence/sprint-18/`. This is not Sandbox installation or release acceptance. |
| Latest main artifact HTTPS/MOTW and identity | PASS | Run `44178302166`, artifact `14371807608`, was downloaded in Sandbox Edge. Guest screenshot `docs/evidence/sprint-18/sandbox-run-44178302166/guest-current-desktop.png` shows the private run and Edge Downloads panel. ZIP: 19,773,889 bytes, SHA-256 `70AEB9CC0830941C182FCEA8E12CC4717710B4EA794416BCB04E6B5B87CEA3E9`, ZoneId=3. Windows Shell extracted EXE: 19,785,632 bytes, SHA-256 `C8FDB9450B73F0C6118056275F2CFB590D06AC60FC01581941A24842453A2955`, ZoneId=3, Authenticode `NotSigned`; all match the CI manifest. Detailed logs: `artifact-discovery.txt`, `artifact-integrity.txt`. |
| New clean Sandbox baseline | PASS | Previous Sandbox evidence was verified on the host before stopping the guest; see `sandbox-rollover.txt`. New guest `7e3ac488-faf5-43d9-8dce-87051cf064b2`, Windows 11 Enterprise build 26100, has no Kardo install/data paths, uninstall entry, or Kardo process. Evidence: `clean-initial-state.txt`. |
| Current run Edge/MOTW in the new clean Sandbox | BLOCKED | CUA windows expose the host terminal, not the guest display. `wsb connect` also did not expose the guest desktop. Do not repeat these UI methods or use a host download. User must use Edge inside the visible new Sandbox to sign into the Private GitHub run page and download artifact `14371807608`; then tell Codex when complete. No download exists in the new guest yet. |
| Current artifact default security observation | UNKNOWN / PARTIAL | User reported no download error or security warning; the Edge screenshot shows the completed download panel without a visible warning. Guest SAC registry state is `VerifiedAndReputablePolicyState=2` (Evaluation), not Enforcement. SmartScreen policy registry values are unset; no branded SmartScreen verdict was observed. Do not generalize this to installer launch or SAC Enforcement. See `security-state.txt`. |
| Current main artifact install, GUI/backend lifecycle and data retention | BLOCKED | The old 0.1.1 guest was closed to avoid downgrade. The new clean guest is ready, but the current package has not been downloaded there because guest UI is inaccessible to CUA. After the user completes the real Edge download, reverify hash/MOTW, then launch only if Windows permits and no warning must be bypassed. Do not downgrade or alter host data. |
| Final release candidate, manifest, installer hash and release readiness | NOT READY | No stable release has been created. Rebuild and re-audit only after release-candidate source changes are settled and clean Windows acceptance is complete. |

## OmniRoute configuration audit - 2026-11-18

- Clean Windows Sandbox `7e3ac488-faf5-43d9-8dce-87051cf064b2`: OmniRoute CLI, process, service, known install paths and loopback port 20128 are absent. Read-only evidence: `docs/evidence/sprint-18/sandbox-run-44178302166/omniroute-state.txt`. Therefore clean-Sandbox OmniRoute install/runtime is **FAIL / NOT INSTALLED**, not an app integration pass.
- Host environment: installed CLI reports OmniRoute 3.8.53; loopback health is `healthy`; the existing KARDO `OmniRouteClient` health adapter returned healthy. No provider catalog, credential, or inference request was made in this audit. This proves the host adapter can reach the service, not that a clean installed KARDO package includes or starts OmniRoute.
- Settings source audit: KARDO can store one OmniRoute inference credential via the authenticated local API; on Windows it is protected with current-user DPAPI. It supports health, model catalog, profiles, and explicit Consultant completion. It does **not** support upstream provider account CRUD/OAuth or automatic transfer of provider credentials to OmniRoute. Provider OAuth is distinct from the separate Gemini Notebook OAuth connector.
- Current safe user flow: configure a provider in OmniRoute's own dashboard using its supported API-key or provider-specific OAuth method; create an OmniRoute inference key; enter only that inference key in KARDO Settings → Providers → OmniRoute API credential; use Check service and Load models. Never enter an upstream provider key or an `oma_live_...` management token in that inference field.
- Direct provider-account management from KARDO remains an actionable Sprint 18 gap. A separate least-privilege management credential store and backend/UI surface must be implemented and verified against local OmniRoute 3.8.53 before claiming automatic transfer. No management credential or provider secret was supplied, and no such flow was attempted. Sprint 18 stays **IN_PROGRESS**.

Static audit and installed-package scenarios remain open: online/offline matrix, OAuth/provider, task/resume, and memory persistence. Do not rerun already passing CI, backend shutdown, or identical installer lifecycle checks without a changed candidate or a specific gap.

## OmniRoute provider-management implementation checkpoint - 2026-11-18

This checkpoint supersedes the earlier static-audit rows saying provider CRUD was wholly absent. It records source and fixture-test progress only; it does **not** claim a real authenticated OmniRoute account operation or a live provider inference.

| Criterion | Status | Evidence / remaining prerequisite |
|---|---|---|
| Clean Windows OmniRoute install and service lifecycle | FAIL / NOT INSTALLED | The clean guest has no OmniRoute command, process, service, known install path or port 20128 listener (`docs/evidence/sprint-18/sandbox-run-44178302166/omniroute-state.txt`). KARDO does not yet install, start, health-monitor or stop an owned OmniRoute runtime. The developer host CLI is 3.8.53 and loopback health returned 200/healthy; this is not packaged-install evidence. |
| KARDO Settings provider API-key management UI | PASS (implementation/build) | The UI supports OpenAI API, Google AI Studio, Vertex, NVIDIA, OpenRouter and local Ollama account creation, edit/key rotation, removal, connection test, model listing and explicit adoption of existing accounts. This is limited to the provider IDs/forms listed in the UI; it does not imply every OmniRoute catalog provider is covered. `npm run build` passed. |
| Management API bridge and ownership safety | PASS (fixture tests); UNKNOWN (live server) | Separate authenticated backend endpoints implement list/create/adopt/update/delete/test/models through OmniRoute management API. New accounts are randomly named to avoid name-based collision, unmanaged accounts are read-only until explicit adoption, and only Kardo-owned records may be edited/deleted. Local errors and responses are allowlisted/redacted; create has compensating delete if local ownership persistence fails. `tests.test_backend.ApiTests.test_omniroute_management_is_separate_redacted_and_owns_only_created_accounts` passed as part of 28 targeted tests. No live mutation was made. |
| Unauthenticated management access rejection | PASS | Read-only request to the actual host OmniRoute 3.8.53 returned HTTP 401 for `GET /api/providers`; `/api/monitoring/health` returned HTTP 200 and `healthy`. No authorization header or secret was used. |
| Management credential separation/protection | PASS (implementation/fixtures); UNKNOWN (actual DPAPI run) | Management and inference keys use separate files and distinct DPAPI purpose entropy; the management token is only returned as an in-memory value to call the management API, never to the WebView. Current Windows DPAPI purpose-isolation test and fake API tests pass. A management Access Token with `admin` scope is needed for provider mutations. The UI accurately discloses the one-time OmniRoute Settings → Access Tokens prerequisite. |
| Provider secret at-rest protection | UNKNOWN / BLOCKED | Kardo forwards provider keys to OmniRoute and does not retain a second copy. It cannot confirm or enable the external OmniRoute database encryption key. Prior host diagnostics recorded a `STORAGE_ENCRYPTION_KEY` warning; no real provider key must be entered until the target OmniRoute instance's at-rest encryption is confirmed. |
| Provider OAuth from KARDO Settings | NOT IMPLEMENTED | KARDO does not yet initiate or complete OmniRoute provider-specific OAuth. The Settings UI states that Codex/GitHub Copilot/Antigravity OAuth is not exposed. No provider OAuth flow was attempted. Do not confuse the separate Gemini Notebook OAuth connector with OmniRoute provider OAuth. |
| Real provider connection test/inference | NOT TESTED | No user-owned key/token was available or used. Fake credentials were used only in negative/redaction fixtures. A real short inference is required after secure configuration and user selection of a provider/model/quota-safe action. |
| User information required | PENDING USER ENTRY IN UI | (1) An OmniRoute 3.8.53 management Access Token with `admin` scope, created once at OmniRoute Settings → Access Tokens; enter it only into KARDO “Management access token”. A `read` token is insufficient for writes. (2) Confirm OmniRoute provider-secret storage encryption is configured. (3) Enter the chosen provider's own API key in KARDO's provider field (Vertex may need project/location settings); for local Ollama no cloud key is needed. (4) Enter the separate OmniRoute inference key in the existing “OmniRoute API credential” field if using KARDO's catalog/inference route. Never paste any of these values in chat or terminal. |
| Sprint 18 overall | IN_PROGRESS | No Sprint 19. Besides the OAuth and service-install gaps above, actual credentialed connection/inference and installed-app task/resume/memory/release criteria remain open in the matrix. |

### Safe checks run for this checkpoint

- Host `omniroute --version`: `3.8.53`.
- Host `GET /api/monitoring/health`: HTTP 200, `healthy`.
- Host unauthenticated `GET /api/providers`: HTTP 401.
- Targeted backend tests (fake credentials only): **28 passed** across OmniRoute client, credential store, migration and provider-management API tests; actual provider keys and OAuth were not used.
- Desktop `npm run build`: **PASS**; Rust `cargo check --locked`: **PASS**. These validate compilation only, not a live provider connection or clean installed service.
- `git diff --check`: **PASS** (line-ending normalization warnings only).

### OmniRoute 3.8.53 compatibility and installation notes

- The installed 3.8.53 source was inspected locally. Its provider management routes use `/api/providers`; provider creation/update is an admin-scoped operation. `/api/providers/client` is intentionally never called because it exposes raw provider credentials.
- The official setup route is the OmniRoute npm package (`npm install -g omniroute`; launch `omniroute`). The clean guest has no OmniRoute runtime and the KARDO installer does not provision it. OmniRoute also documents a Windows desktop package, but KARDO has not bundled or orchestrated that installer, and doing so is not yet verified as a service lifecycle strategy.
- Provider OAuth endpoints vary by provider and flow, including browser callbacks and device-code variants. The generic route presence does not prove that a specific OAuth provider/flow is supported and correctly completes in KARDO. Do not implement a generic guessed callback.
- The one-time management-token panel step means the strict goal “OmniRoute panel never required” is not yet met. Subsequent API-key provider changes can be performed from KARDO once that credential is securely set and verified.

## Run 44178302166 Sandbox artifact evidence - 2026-11-18

The real Sandbox guest is Windows 11 Enterprise build 26100. User-reported Edge download had no error/security warning. The guest screenshot confirms Edge's download panel for the private artifact; it does not show installer launch. ZIP/EXE integrity, ZoneId=3, and NotSigned status all PASS against the CI manifest (see the matrix above and `docs/evidence/sprint-18/sandbox-run-44178302166/`). SAC is Evaluation. SmartScreen-specific installer behavior is not tested.

The current guest is not clean: it has an existing Kardo 0.1.1 installation and a SQLite database in `%APPDATA%\app.kardo.desktop`; the current CI installer is version 0.1.0. No installer was run to avoid an unplanned downgrade or data mutation. Current package install, GUI/backend lifecycle and data retention remain BLOCKED pending a fresh guest or an explicitly approved downgrade test. No application data, installation, security policy or Git state was changed by this evidence capture.

The user then authorized closing only the prior Sandbox and opening a clean one. All old evidence was confirmed present on the host first; prior guest `3c9f2f22-5b49-4f32-957f-4ec35f7bb731` was stopped, and new guest `7e3ac488-faf5-43d9-8dce-87051cf064b2` started. Clean baseline PASS is recorded in `clean-initial-state.txt`. CUA and `wsb connect` both showed host terminal surfaces rather than guest desktop, so the Edge download is waiting for a manual user action. See `sandbox-rollover.txt`; no host user data was removed.

## OmniRoute integration commit and Hosted CI - 2026-11-18

The provider-management implementation was pushed to Private `main` in commit `50459db247cca5609addd8bd943ae198e7d871ad`. Hosted Windows run `44320967017` completed successfully, including backend tests, frozen-backend smoke, frontend build, Rust check, NSIS installer, manifest, and artifact upload. Exact downloaded artifact evidence is in `docs/evidence/sprint-18/run-44320967017/`: installer `Kardo-Setup-x64.exe`, 19,798,357 bytes, SHA-256 `51b20eae489c9f6cf66397e35cf9e3764827ab87d220bbf2750e103143eccd45`, `NotSigned`; it matches the CI manifest and source commit. This test artifact was not installed and is not a release.

The real host OmniRoute read-only `doctor --json` reported a `STORAGE_ENCRYPTION_KEY` warning and exited 1. No warning detail or key was printed. Do not submit a real upstream API key until the target OmniRoute service's storage encryption is configured and any existing stored provider credentials are safely migrated/backed up. Sprint 18 remains IN_PROGRESS; OAuth, live provider inference, managed clean install/runtime, and other release acceptance are still open.

## OmniRoute current acceptance snapshot - 2026-11-18

This snapshot supersedes the initial provider-management FAIL row above, but does not close Sprint 18.

| Criterion | Current result | Evidence / remaining action |
|---|---|---|
| OmniRoute present in a clean Windows install | FAIL | Clean Sandbox has no OmniRoute runtime; Kardo does not provision or lifecycle-manage it. |
| Kardo Settings API-key provider management | PASS (code/build scope only) | Six UI entries: OpenAI API, Google AI Studio, Vertex, NVIDIA, OpenRouter, Ollama. CRUD, explicit adoption, rotation, test and model listing are implemented. This does not mean every OmniRoute provider is exposed. |
| Kardo-to-OmniRoute management synchronization | PASS (fixtures); UNKNOWN (authenticated live instance) | 28 targeted tests cover CRUD, redaction, ownership and compensation. Actual host rejects unauthenticated listing (401); no admin token was used for a live write. |
| Management/inference credential separation | PASS (implementation/fixtures); UNKNOWN (installed DPAPI end-to-end) | Separate current-user DPAPI files/purpose entropy; actual provider credential not entered. |
| Provider OAuth initiated in Kardo | NOT IMPLEMENTED | Codex, Copilot and Antigravity provider OAuth are not exposed. The separate Gemini Notebook OAuth is unrelated. |
| Provider-secret at-rest encryption on target OmniRoute | BLOCKED | Read-only `omniroute doctor --json` exits 1 and reports `STORAGE_ENCRYPTION_KEY`; resolve safely on the target service before any upstream secret is submitted. |
| Real account connection and inference | BLOCKED / NOT TESTED | No user-owned secret used. After encryption is verified, user must enter credentials in Kardo Settings and authorize one quota-safe short request. |
| OmniRoute panel-free setup | FAIL | An admin-scoped management Access Token must currently be provisioned once in OmniRoute Settings. |

Other Sprint 18 release criteria remain open: clean current-package install/lifecycle, online/offline installer matrix, installed task/resume and memory persistence, and full release-candidate acceptance. Sprint 18 remains IN_PROGRESS; Sprint 19 NOT STARTED. No release was created.

### Safe user entry sequence

1. First verify/configure at-rest encryption for the exact OmniRoute instance using its supported deployment method, with existing credentials backed up/migrated safely. Do not paste a key into Kardo until this check is clean.
2. Create an OmniRoute management Access Token with `admin` scope in OmniRoute Settings → Access Tokens; enter it only in KARDO Settings → OmniRoute management credential. This one-time panel step is currently unavoidable.
3. Enter the chosen provider's API key only into its provider-specific secure field in KARDO Settings. Vertex may additionally require project/location configuration; Ollama needs no cloud API key.
4. If Kardo catalog/inference is also required, enter the separate OmniRoute inference credential in the existing inference field. Never reuse the admin token there.
5. Run connection test/model discovery first. For a real inference, select a model/request with known acceptable quota or cost; credentials must never be sent in chat, terminal, or logs.
