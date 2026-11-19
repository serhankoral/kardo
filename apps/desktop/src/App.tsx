import { useCallback, useEffect, useState } from "react";
import { invoke } from "@tauri-apps/api/core";
import packageInfo from "../package.json";

type BackendHealth = {
  status: string;
  schema_version: number;
};

type OmniRouteHealth = {
  credential_configured: boolean;
  health: { status: string; version: string | null };
};

type OmniRouteModel = {
  id: string;
  provider: string | null;
  context_length: number | null;
  capabilities: string[];
  reasoning_efforts: string[];
};

type OmniRouteModelResponse = { models: OmniRouteModel[] };
type OmniRouteProvider = {
  id: string;
  provider: string;
  display_name: string;
  url: string;
  isActive?: boolean;
  testStatus?: string;
  managed_by_kardo: boolean;
};
type OmniRouteProviderTest = { success?: boolean; status?: string; message?: string; latencyMs?: number; modelCount?: number };
type OmniRouteProviderKind = "openai" | "gemini" | "vertex" | "nvidia" | "openrouter" | "ollama-local";
type RoutingProfileName = "kardo-default" | "kardo-planner" | "kardo-consultant" | "kardo-local";
type PlannerModelGroup = "codex-app-server" | RoutingProfileName;
type OmniRouteSelection = {
  profile: string;
  model: Pick<OmniRouteModel, "id" | "provider" | "capabilities" | "reasoning_efforts">;
};
type StoredRoutingProfile = {
  name: RoutingProfileName;
  preferred_model_ids: string[];
  reasoning_effort: string | null;
};
type LocalStatus = {
  status: string;
  version: string;
  models: string[];
  qwen_models: string[];
  qwen_available: boolean;
};
type LocalResult = { model: string; response: string; truncated: boolean };
type MemoryItem = {
  memory_id: string;
  scope_type: string;
  scope_id: string;
  content: string;
  provenance: string;
  score: number;
};
type Mem0Result = { memory: string; score: number | null; source: "mem0" };
type TaskRecord = {
  task_id: string;
  request: { title?: string; prompt?: string; model_group?: PlannerModelGroup };
  status: string;
  created_at: number;
};
type TaskEvent = {
  sequence: number;
  event_type: string;
  from_status: string | null;
  to_status: string | null;
  occurred_at: number;
  details: Record<string, unknown>;
};
type TaskDetail = TaskRecord & { events: TaskEvent[] };
type OrchestrationState = {
  state: string;
  planner_role: string;
  reason_code: string | null;
  plan: {
    plan_id: string;
    status: string;
    digest: string;
    title: string;
    summary: string;
    steps: Array<{ id: string; title: string; description: string; kind: string; depends_on: string[] }>;
  } | null;
};
type ExecutionCapabilities = {
  windows: boolean;
  docker_cli: boolean;
  docker_daemon: boolean;
  wsl_cli: boolean;
  wsl_distros: string[];
  usable_wsl_distros: string[];
};
type Locale = "en" | "tr";
type NotebookStatus = { configured: boolean; authorized: boolean; scope: string; read_only: boolean };
type CopilotOAuthStatus = { configured: boolean; authorized: boolean; pending: boolean; access_token_expires_at: number | null; account_login?: string | null };
type CodexAuthStatus = { status: string; account_type?: string | null; reason_code?: string | null };
type NotebookList = { notebooks: Array<{ name?: string; displayName?: string; description?: string }>; next_page_token: string | null };

function supportsProfile(model: OmniRouteModel, profile: RoutingProfileName) {
  if (profile === "kardo-default") return model.capabilities.includes("tool_calling");
  if (profile === "kardo-planner" || profile === "kardo-consultant") {
    return model.capabilities.includes("reasoning");
  }
  return model.provider?.toLowerCase() === "ollama" || model.provider?.toLowerCase() === "ollama-local";
}

export default function App() {
  const [locale, setLocale] = useState<Locale>("en");
  const [localeMessage, setLocaleMessage] = useState<string | null>(null);
  const [backend, setBackend] = useState<BackendHealth | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [checking, setChecking] = useState(true);
  const [omniHealth, setOmniHealth] = useState<OmniRouteHealth | null>(null);
  const [omniModels, setOmniModels] = useState<OmniRouteModel[]>([]);
  const [omniCredential, setOmniCredential] = useState("");
  const [omniBusy, setOmniBusy] = useState(false);
  const [omniMessage, setOmniMessage] = useState<string | null>(null);
  const [managementConfigured, setManagementConfigured] = useState(false);
  const [managementCredential, setManagementCredential] = useState("");
  const [providerConnections, setProviderConnections] = useState<OmniRouteProvider[]>([]);
  const [providerKind, setProviderKind] = useState<OmniRouteProviderKind>("openai");
  const [providerName, setProviderName] = useState("");
  const [providerUrl, setProviderUrl] = useState("https://api.openai.com/v1");
  const [providerApiKey, setProviderApiKey] = useState("");
  const [providerSpecificJson, setProviderSpecificJson] = useState("");
  const [editingProviderId, setEditingProviderId] = useState<string | null>(null);
  const [providerMessage, setProviderMessage] = useState<string | null>(null);
  const [providerModels, setProviderModels] = useState<Record<string, string[]>>({});
  const [providerBusyId, setProviderBusyId] = useState<string | null>(null);
  const [profileName, setProfileName] = useState<RoutingProfileName>("kardo-default");
  const [profileModel, setProfileModel] = useState("");
  const [profileEffort, setProfileEffort] = useState("");
  const [selection, setSelection] = useState<OmniRouteSelection | null>(null);
  const [localStatus, setLocalStatus] = useState<LocalStatus | null>(null);
  const [localModel, setLocalModel] = useState("");
  const [localPrompt, setLocalPrompt] = useState("");
  const [localResult, setLocalResult] = useState<LocalResult | null>(null);
  const [localBusy, setLocalBusy] = useState(false);
  const [localMessage, setLocalMessage] = useState<string | null>(null);
  const [memoryScope, setMemoryScope] = useState("project");
  const [memoryScopeId, setMemoryScopeId] = useState("default");
  const [memoryContent, setMemoryContent] = useState("");
  const [memoryConsent, setMemoryConsent] = useState(false);
  const [memoryQuery, setMemoryQuery] = useState("");
  const [memoryItems, setMemoryItems] = useState<MemoryItem[]>([]);
  const [memoryVaultPath, setMemoryVaultPath] = useState("");
  const [memoryMessage, setMemoryMessage] = useState<string | null>(null);
  const [memoryBusy, setMemoryBusy] = useState(false);
  const [mem0Configured, setMem0Configured] = useState(false);
  const [mem0Credential, setMem0Credential] = useState("");
  const [mem0Consent, setMem0Consent] = useState(false);
  const [mem0Items, setMem0Items] = useState<Mem0Result[]>([]);
  const [notebookStatus, setNotebookStatus] = useState<NotebookStatus | null>(null);
  const [notebookClientId, setNotebookClientId] = useState("");
  const [notebooks, setNotebooks] = useState<NotebookList["notebooks"]>([]);
  const [notebookMessage, setNotebookMessage] = useState<string | null>(null);
  const [notebookBusy, setNotebookBusy] = useState(false);
  const [confirmNotebookDisable, setConfirmNotebookDisable] = useState(false);
  const [copilotOAuthStatus, setCopilotOAuthStatus] = useState<CopilotOAuthStatus | null>(null);
  const [copilotOAuthClientId, setCopilotOAuthClientId] = useState("");
  const [copilotOAuthUserCode, setCopilotOAuthUserCode] = useState<string | null>(null);
  const [copilotOAuthMessage, setCopilotOAuthMessage] = useState<string | null>(null);
  const [copilotOAuthBusy, setCopilotOAuthBusy] = useState(false);
  const [confirmCopilotDisconnect, setConfirmCopilotDisconnect] = useState(false);
  const [tasks, setTasks] = useState<TaskRecord[]>([]);
  const [taskTitle, setTaskTitle] = useState("");
  const [taskPrompt, setTaskPrompt] = useState("");
  const [expectedArtifactPath, setExpectedArtifactPath] = useState("");
  const [expectedArtifactSha256, setExpectedArtifactSha256] = useState("");
  const [taskWorkspace, setTaskWorkspace] = useState("");
  const [plannerModelGroup, setPlannerModelGroup] = useState<PlannerModelGroup>("codex-app-server");
  const [plannerGroupOpen, setPlannerGroupOpen] = useState(false);
  const [taskMessage, setTaskMessage] = useState<string | null>(null);
  const [taskBusy, setTaskBusy] = useState(false);
  const [taskDetail, setTaskDetail] = useState<TaskDetail | null>(null);
  const [orchestration, setOrchestration] = useState<OrchestrationState | null>(null);
  const [consultantReview, setConsultantReview] = useState<Record<string, unknown> | null>(null);
  const [consultantUsage, setConsultantUsage] = useState<Record<string, unknown> | null>(null);
  const [plannerUsage, setPlannerUsage] = useState<Record<string, unknown> | null>(null);
  const [consultantProvider, setConsultantProvider] = useState<"codex-app-server" | "omniroute">("codex-app-server");
  const [codexAuth, setCodexAuth] = useState<CodexAuthStatus | null>(null);
  const [codexAuthMessage, setCodexAuthMessage] = useState<string | null>(null);
  const [detailMessage, setDetailMessage] = useState<string | null>(null);
  const [execution, setExecution] = useState<ExecutionCapabilities | null>(null);
  const [executionMessage, setExecutionMessage] = useState<string | null>(null);
  const [preferredExecution, setPreferredExecution] = useState("auto");
  const [requiresIsolation, setRequiresIsolation] = useState(false);
  const [tokenUsage, setTokenUsage] = useState<Record<string, number> | null>(null);
  const connected = backend?.status === "ok";
  const tr = locale === "tr";

  const checkCodexAuth = async () => {
    try {
      const result = await invoke<CodexAuthStatus>("codex_auth_status");
      setCodexAuth(result);
      setCodexAuthMessage(null);
    } catch (reason) {
      setCodexAuth(null);
      setCodexAuthMessage((tr ? "Codex durumu denetlenemedi: " : "Could not check Codex status: ") + String(reason));
    }
  };

  const connectCodex = async () => {
    setCodexAuthMessage(null);
    try {
      const result = await invoke<{ status: string; login_url?: string }>("codex_login_start");
      if (result.login_url) await invoke("open_codex_login_url", { url: result.login_url });
      setCodexAuth({ status: result.status });
      setCodexAuthMessage(tr
        ? "Resmi Codex oturumu tarayıcıda açıldı. Tamamladıktan sonra bağlantıyı denetleyin."
        : "The official Codex sign-in page opened. Check the connection after completing it.");
    } catch (reason) {
      setCodexAuthMessage((tr ? "Codex bağlantısı başlatılamadı: " : "Could not start Codex sign-in: ") + String(reason));
    }
  };

  const changeLocale = async (next: Locale) => {
    setLocale(next);
    setLocaleMessage(null);
    try {
      await invoke("set_locale", { locale: next });
    } catch (reason) {
      setLocaleMessage(tr ? `Dil tercihi saklanamadı: ${String(reason)}` : `Language preference could not be saved: ${String(reason)}`);
    }
  };

  const checkBackend = useCallback(async () => {
    setChecking(true);
    setError(null);
    try {
      const health = await invoke<BackendHealth>("backend_health");
      setBackend(health);
    } catch (reason) {
      setBackend(null);
      setError(reason instanceof Error ? reason.message : String(reason));
    } finally {
      setChecking(false);
    }
  }, []);

  useEffect(() => {
    void checkBackend();
  }, [checkBackend]);

  useEffect(() => {
    if (!connected) return;
    let current = true;
    void invoke<{ locale: Locale }>("get_locale")
      .then((value) => { if (current && (value.locale === "en" || value.locale === "tr")) setLocale(value.locale); })
      .catch((reason) => { if (current) setLocaleMessage(`Language preference could not be loaded: ${String(reason)}`); });
    return () => { current = false; };
  }, [connected]);

  useEffect(() => {
    if (!connected) return;
    let current = true;
    void invoke<CopilotOAuthStatus>("github_copilot_oauth_status")
      .then((value) => { if (current) setCopilotOAuthStatus(value); })
      .catch((reason) => { if (current) setCopilotOAuthMessage(`Copilot status failed: ${String(reason)}`); });
    return () => { current = false; };
  }, [connected]);

  useEffect(() => {
    if (!connected) return;
    let current = true;
    void invoke<NotebookStatus>("gemini_notebook_status")
      .then((value) => { if (current) setNotebookStatus(value); })
      .catch((reason) => { if (current) setNotebookMessage(`Gemini Notebook status failed: ${String(reason)}`); });
    return () => { current = false; };
  }, [connected]);

  const saveNotebookClient = async () => {
    setNotebookBusy(true); setNotebookMessage(null);
    try {
      await invoke("gemini_notebook_configure", { clientId: notebookClientId });
      setNotebookStatus(await invoke<NotebookStatus>("gemini_notebook_status"));
      setNotebookMessage(tr ? "OAuth istemci kimliği bu cihazda kaydedildi." : "OAuth client ID saved on this device.");
    } catch (reason) {
      setNotebookMessage(`Gemini Notebook setup failed: ${String(reason)}`);
    } finally { setNotebookBusy(false); }
  };

  const connectNotebook = async () => {
    setNotebookBusy(true); setNotebookMessage(null);
    try {
      const flow = await invoke<{ authorization_url: string }>("gemini_notebook_oauth_start");
      await invoke("open_google_oauth_url", { url: flow.authorization_url });
      setNotebookMessage(tr ? "Google hesabı onayı sistem tarayıcısında bekleniyor." : "Complete Google consent in your system browser.");
    } catch (reason) {
      setNotebookMessage(`Gemini Notebook connection failed: ${String(reason)}`);
    } finally { setNotebookBusy(false); }
  };

  const loadNotebooks = async () => {
    setNotebookBusy(true); setNotebookMessage(null);
    try {
      const result = await invoke<NotebookList>("gemini_notebook_list");
      setNotebooks(result.notebooks);
      setNotebookMessage(tr ? `${result.notebooks.length} defter listelendi (salt okunur).` : `${result.notebooks.length} notebooks loaded (read only).`);
    } catch (reason) {
      setNotebookMessage(`Gemini Notebook request failed: ${String(reason)}`);
    } finally { setNotebookBusy(false); }
  };

  const disableNotebook = async () => {
    setNotebookBusy(true); setNotebookMessage(null);
    try {
      await invoke("gemini_notebook_disable");
      setNotebookStatus(await invoke<NotebookStatus>("gemini_notebook_status"));
      setNotebookClientId(""); setNotebooks([]); setConfirmNotebookDisable(false);
      setNotebookMessage(tr ? "Gemini Notebook bağlantısı ve yerel belirteç kaldırıldı." : "Gemini Notebook connection and local token removed.");
    } catch (reason) {
      setNotebookMessage(`Gemini Notebook disconnect failed: ${String(reason)}`);
    } finally { setNotebookBusy(false); }
  };

  const saveCopilotOAuthClient = async () => {
    setCopilotOAuthBusy(true); setCopilotOAuthMessage(null);
    try {
      await invoke("github_copilot_oauth_configure", { clientId: copilotOAuthClientId });
      setCopilotOAuthStatus(await invoke<CopilotOAuthStatus>("github_copilot_oauth_status"));
      setCopilotOAuthClientId("");
      setCopilotOAuthMessage(tr ? "GitHub OAuth client ID bu cihazda kaydedildi." : "GitHub OAuth client ID saved on this device.");
    } catch (reason) {
      setCopilotOAuthMessage(`GitHub Copilot setup failed: ${String(reason)}`);
    } finally { setCopilotOAuthBusy(false); }
  };

  const startCopilotOAuth = async () => {
    setCopilotOAuthBusy(true); setCopilotOAuthMessage(null); setCopilotOAuthUserCode(null);
    try {
      const flow = await invoke<{ user_code: string; verification_uri: string; interval: number; expires_in: number }>("github_copilot_oauth_start");
      await invoke("open_github_copilot_verification_url", { url: flow.verification_uri });
      setCopilotOAuthUserCode(flow.user_code);
      setCopilotOAuthMessage(tr
        ? `GitHub sayfasında bu kodu girin. Onaydan sonra “Yetkilendirmeyi denetle”yi seçin. Kod ${Math.floor(flow.expires_in / 60)} dakika geçerlidir.`
        : `Enter this code on GitHub. After approving, select “Check authorization”. The code expires in ${Math.floor(flow.expires_in / 60)} minutes.`);
    } catch (reason) {
      setCopilotOAuthMessage(`GitHub Copilot sign-in failed: ${String(reason)}`);
    } finally { setCopilotOAuthBusy(false); }
  };

  const pollCopilotOAuth = async () => {
    setCopilotOAuthBusy(true);
    try {
      const result = await invoke<{ status: "pending" | "connected"; interval?: number }>("github_copilot_oauth_poll");
      if (result.status === "connected") {
        setCopilotOAuthUserCode(null);
        setCopilotOAuthMessage(tr ? "GitHub Copilot hesabı bağlandı." : "GitHub Copilot account connected.");
        setCopilotOAuthStatus(await invoke<CopilotOAuthStatus>("github_copilot_oauth_status"));
      } else {
        setCopilotOAuthMessage(tr
          ? `GitHub onayı bekleniyor. Bir sonraki denemeden önce ${result.interval ?? 5} saniye bekleyin.`
          : `Waiting for GitHub approval. Wait ${result.interval ?? 5} seconds before checking again.`);
      }
    } catch (reason) {
      setCopilotOAuthMessage(`GitHub Copilot authorization check failed: ${String(reason)}`);
      setCopilotOAuthStatus(await invoke<CopilotOAuthStatus>("github_copilot_oauth_status").catch(() => null));
    } finally { setCopilotOAuthBusy(false); }
  };

  const disconnectCopilotOAuth = async () => {
    setCopilotOAuthBusy(true); setCopilotOAuthMessage(null);
    try {
      await invoke("github_copilot_oauth_disconnect");
      setCopilotOAuthStatus(await invoke<CopilotOAuthStatus>("github_copilot_oauth_status"));
      setCopilotOAuthUserCode(null); setCopilotOAuthClientId(""); setConfirmCopilotDisconnect(false);
      setCopilotOAuthMessage(tr ? "GitHub Copilot tokenı ve OAuth istemci ayarı kaldırıldı." : "GitHub Copilot token and OAuth client setting removed.");
    } catch (reason) {
      setCopilotOAuthMessage(`GitHub Copilot disconnect failed: ${String(reason)}`);
    } finally { setCopilotOAuthBusy(false); }
  };
  const testCopilotSdk = async () => {
    setCopilotOAuthBusy(true); setCopilotOAuthMessage(null);
    try {
      const result = await invoke<{ connected: boolean; model: string; tools_enabled: boolean }>("github_copilot_sdk_test");
      setCopilotOAuthMessage(result.connected
        ? (tr ? `Copilot SDK bağlantısı başarılı (${result.model}); dosya araçları kapalı.` : `Copilot SDK connection passed (${result.model}); file tools are disabled.`)
        : (tr ? "Copilot SDK bağlantısı kurulamadı." : "Copilot SDK connection did not complete."));
    } catch (reason) {
      setCopilotOAuthMessage(`GitHub Copilot SDK test failed: ${String(reason)}`);
    } finally { setCopilotOAuthBusy(false); }
  };

  const checkOmniRoute = useCallback(async () => {
    setOmniBusy(true);
    setOmniMessage(null);
    let result: OmniRouteHealth;
    try {
      result = await invoke<OmniRouteHealth>("omniroute_health");
      setOmniHealth(result);
    } catch (reason) {
      setOmniHealth(null);
      setManagementConfigured(false);
      setProviderConnections([]);
      const safeDiagnostic = String(reason).match(/\b(?:omniroute_[a-z_]+|HTTP [45]\d{2})\b/i)?.[0];
      setOmniMessage(safeDiagnostic
        ? `OmniRoute health could not be read (${safeDiagnostic}). Check that its local service is running.`
        : "OmniRoute health could not be read. Check that its local service is running.");
      setOmniBusy(false);
      return;
    }

    let management: { configured: boolean };
    try {
      management = await invoke<{ configured: boolean }>("omniroute_management_status");
    } catch {
      setManagementConfigured(false);
      setProviderConnections([]);
      setOmniMessage("OmniRoute is reachable, but Kardo could not read provider-management status.");
      setOmniBusy(false);
      return;
    }

    setManagementConfigured(management.configured);
    if (!management.configured) {
      setProviderConnections([]);
      setOmniBusy(false);
      return;
    }

    try {
      const accounts = await invoke<{ connections: OmniRouteProvider[] }>("omniroute_provider_connections");
      setProviderConnections(accounts.connections);
    } catch {
      setProviderConnections([]);
      setOmniMessage("OmniRoute is reachable and management is configured, but provider accounts could not be loaded.");
    } finally {
      setOmniBusy(false);
    }
  }, []);

  const refreshProviderConnections = async () => {
    const result = await invoke<{ connections: OmniRouteProvider[] }>("omniroute_provider_connections");
    setProviderConnections(result.connections);
  };

  const saveManagementCredential = async () => {
    setOmniBusy(true); setProviderMessage(null);
    try {
      await invoke("omniroute_management_save_credential", { credential: managementCredential });
      setManagementCredential(""); setManagementConfigured(true);
      await refreshProviderConnections();
      setProviderMessage("Management credential verified and stored separately from inference credentials.");
    } catch {
      setProviderMessage("Management credential was rejected or could not be stored. Existing saved credentials were preserved.");
    } finally { setOmniBusy(false); }
  };

  const removeManagementCredential = async () => {
    setOmniBusy(true);
    try {
      await invoke("omniroute_management_delete_credential");
      setManagementConfigured(false); setProviderConnections([]);
      setProviderMessage("Management credential removed. Existing OmniRoute accounts were not changed.");
    } catch { setProviderMessage("Management credential could not be removed."); }
    finally { setOmniBusy(false); }
  };

  const createProviderConnection = async () => {
    setOmniBusy(true); setProviderMessage(null);
    try {
      const providerData = providerSpecificJson.trim() ? JSON.parse(providerSpecificJson) : undefined;
      if (providerData !== undefined && (providerData === null || Array.isArray(providerData) || typeof providerData !== "object")) {
        throw new Error("Provider-specific settings must be a JSON object.");
      }
      if (editingProviderId) {
        await invoke("omniroute_provider_update", { connectionId: editingProviderId, input: {
          name: providerName.trim(), url: providerUrl.trim(), api_key: providerApiKey || null,
          ...(providerData ? { provider_specific_data: providerData } : {}),
        } });
      } else {
        await invoke("omniroute_provider_create", { input: {
          provider: providerKind, name: providerName.trim(), url: providerUrl.trim(),
          api_key: providerApiKey || null,
          ...(providerData ? { provider_specific_data: providerData } : {}),
        } });
      }
      setProviderName(""); setProviderApiKey(""); setProviderSpecificJson(""); setEditingProviderId(null);
      await refreshProviderConnections();
      setProviderMessage(editingProviderId ? "Provider account updated. The secret is not shown again." : "Provider account added to OmniRoute. The secret is not shown again.");
    } catch (reason) {
      setProviderMessage(reason instanceof SyntaxError ? "Provider-specific settings must be valid JSON." : "Provider account could not be saved. Check the service, URL and provider settings.");
    } finally { setOmniBusy(false); }
  };

  const editProviderConnection = (account: OmniRouteProvider) => {
    if (!account.managed_by_kardo) return;
    setEditingProviderId(account.id);
    setProviderKind(account.provider as OmniRouteProviderKind);
    setProviderName(account.display_name);
    setProviderUrl(account.url);
    setProviderApiKey("");
    setProviderSpecificJson("");
    setProviderMessage("Editing a KARDO-managed account. Leave the key empty to keep its current key.");
    document.getElementById("providers")?.scrollIntoView({ behavior: "smooth", block: "start" });
  };

  const adoptProviderConnection = async (account: OmniRouteProvider) => {
    if (!window.confirm(`Allow Kardo to manage ${account.display_name}? This only records ownership; it does not change the OmniRoute account.`)) return;
    setProviderBusyId(account.id); setProviderMessage(null);
    try {
      await invoke("omniroute_provider_adopt", { connectionId: account.id });
      await refreshProviderConnections();
      setProviderMessage(`${account.display_name} is now manageable from Kardo. No OmniRoute account settings were changed.`);
    } catch { setProviderMessage(`${account.display_name} could not be adopted.`); }
    finally { setProviderBusyId(null); }
  };

  const testProviderConnection = async (account: OmniRouteProvider) => {
    setProviderBusyId(account.id); setProviderMessage(null);
    try {
      const result = await invoke<OmniRouteProviderTest>("omniroute_provider_test", { connectionId: account.id });
      setProviderMessage(`${account.display_name}: ${result.success === true ? "connection passed" : result.status ?? "connection failed"}${result.latencyMs != null ? ` · ${result.latencyMs} ms` : ""}`);
      await refreshProviderConnections();
    } catch { setProviderMessage(`${account.display_name}: connection test failed; credentials and remote response details were withheld.`); }
    finally { setProviderBusyId(null); }
  };

  const loadProviderModels = async (account: OmniRouteProvider) => {
    setProviderBusyId(account.id); setProviderMessage(null);
    try {
      const result = await invoke<{ models: string[] }>("omniroute_provider_models", { connectionId: account.id });
      setProviderModels((current) => ({ ...current, [account.id]: result.models }));
      setProviderMessage(`${result.models.length} models loaded for ${account.display_name}.`);
    } catch { setProviderMessage(`Models could not be loaded for ${account.display_name}.`); }
    finally { setProviderBusyId(null); }
  };

  const removeProviderConnection = async (account: OmniRouteProvider) => {
    if (!account.managed_by_kardo || !window.confirm(`Remove ${account.display_name} from OmniRoute?`)) return;
    setProviderBusyId(account.id); setProviderMessage(null);
    try {
      await invoke("omniroute_provider_delete", { connectionId: account.id });
      await refreshProviderConnections();
      setProviderModels((current) => { const next = { ...current }; delete next[account.id]; return next; });
      setProviderMessage(`${account.display_name} removed.`);
    } catch { setProviderMessage(`${account.display_name} could not be removed.`); }
    finally { setProviderBusyId(null); }
  };

  useEffect(() => {
    if (connected) void checkOmniRoute();
  }, [connected, checkOmniRoute]);

  const checkLocal = useCallback(async () => {
    setLocalBusy(true);
    setLocalMessage(null);
    try {
      const result = await invoke<LocalStatus>("local_status");
      setLocalStatus(result);
      setLocalModel((current) => result.models.includes(current) ? current : result.qwen_models[0] ?? result.models[0] ?? "");
    } catch {
      setLocalStatus(null);
      setLocalMessage("Local Ollama is unavailable. Local-only work will not fall back to cloud providers.");
    } finally {
      setLocalBusy(false);
    }
  }, []);

  useEffect(() => {
    if (connected) void checkLocal();
  }, [connected, checkLocal]);

  const checkMem0 = useCallback(async () => {
    try {
      const status = await invoke<{ configured: boolean }>("mem0_status");
      setMem0Configured(status.configured);
    } catch {
      setMem0Configured(false);
    }
  }, []);

  useEffect(() => {
    if (connected) void checkMem0();
  }, [connected, checkMem0]);

  const loadTasks = useCallback(async () => {
    setTaskBusy(true);
    try {
      const result = await invoke<{ tasks: TaskRecord[] }>("tasks_list");
      setTasks(result.tasks);
      setTaskMessage(null);
    } catch {
      setTaskMessage(tr ? "Görevler yüklenemedi." : "Tasks could not be loaded.");
    } finally {
      setTaskBusy(false);
    }
  }, [tr]);

  useEffect(() => {
    if (connected) void loadTasks();
  }, [connected, loadTasks]);

  useEffect(() => {
    if (connected) void checkCodexAuth();
  }, [connected]);

  const createTask = async () => {
    setTaskBusy(true);
    setTaskMessage(null);
    try {
      await invoke("task_create", {
        title: taskTitle, prompt: taskPrompt, idempotencyKey: crypto.randomUUID(),
        modelGroup: plannerModelGroup,
        expectedArtifactPath: expectedArtifactPath.trim() || null,
        expectedArtifactSha256: expectedArtifactSha256.trim() || null,
      });
      setTaskTitle("");
      setTaskPrompt("");
      setExpectedArtifactPath("");
      setExpectedArtifactSha256("");
      setTaskMessage(tr ? "Görev kuyruğa eklendi. Yürütme ayrı bir onay kapısına bağlı." : "Task queued. Execution still requires its separate approval gate.");
      await loadTasks();
    } catch {
      setTaskMessage(tr ? "Görev oluşturulamadı." : "Task could not be created.");
    } finally {
      setTaskBusy(false);
    }
  };

  const checkExecution = async () => {
    try {
      const result = await invoke<ExecutionCapabilities>("execution_capabilities");
      setExecution(result);
      setExecutionMessage(null);
    } catch {
      setExecution(null);
      setExecutionMessage(tr ? "Çalıştırma sağlayıcıları denetlenemedi." : "Execution providers could not be checked.");
    }
  };

  const selectExecution = async (preferred: string, requiresIsolation: boolean) => {
    try {
      const result = await invoke<{ provider: string }>("execution_select", { preferred, requiresIsolation });
      setExecutionMessage((tr ? "Seçilen sağlayıcı: " : "Selected provider: ") + result.provider);
    } catch (reason) {
      setExecutionMessage((tr ? "Sağlayıcı seçimi başarısız: " : "Provider selection failed: ") + String(reason));
    }
  };

  const loadTokenUsage = async (taskId: string) => {
    try {
      const result = await invoke<Record<string, number>>("token_usage", { scopeType: "task", scopeId: taskId });
      setTokenUsage(result);
    } catch {
      setTokenUsage(null);
    }
  };

  const showTaskDetails = async (taskId: string) => {
    setDetailMessage(null);
    setTaskDetail(null);
    setOrchestration(null);
    try {
      const detail = await invoke<TaskDetail>("task_details", { taskId });
      setTaskDetail(detail);
      try {
        setOrchestration(await invoke<OrchestrationState>("task_orchestration", { taskId }));
      } catch {
        setOrchestration(null);
      }
    } catch (reason) {
      setDetailMessage(tr ? `Görev ayrıntıları alınamadı: ${String(reason)}` : `Task details could not be loaded: ${String(reason)}`);
    }
  };

  const refreshExecutionState = useCallback(async (taskId: string) => {
    try {
      const detail = await invoke<TaskDetail>("task_details", { taskId });
      setTaskDetail(detail);
      try {
        setOrchestration(await invoke<OrchestrationState>("task_orchestration", { taskId }));
      } catch {
        setOrchestration(null);
      }
    } catch {
      // Keep the last observed state visible if a transient poll fails.
    }
  }, []);

  useEffect(() => {
    if (!taskDetail || taskDetail.status !== "running") return;
    const taskId = taskDetail.task_id;
    const timer = window.setInterval(() => void refreshExecutionState(taskId), 1000);
    return () => window.clearInterval(timer);
  }, [taskDetail?.task_id, taskDetail?.status, refreshExecutionState]);

  const analyzeTask = async (taskId: string, modelGroup: PlannerModelGroup) => {
    if (!taskWorkspace.trim()) return;
    setTaskBusy(true);
    setTaskMessage(null);
    try {
      const result = await invoke<{ run: Record<string, unknown>; plan: OrchestrationState }>("task_analyze", {
        taskId, workspace: taskWorkspace.trim(), modelGroup,
      });
      const outcome = result.run.outcome;
      const usage = outcome && typeof outcome === "object"
        ? (outcome as Record<string, unknown>).planner_usage
        : null;
      setPlannerUsage(usage && typeof usage === "object" ? usage as Record<string, unknown> : null);
      setOrchestration(result.plan);
      setTaskMessage(tr
        ? `Plan analizi: ${String(result.run.state ?? "unknown")}. Planı onaylamak yürütmeyi başlatmaz.`
        : `Plan analysis: ${String(result.run.state ?? "unknown")}. Approving a plan does not start execution.`);
      await showTaskDetails(taskId);
    } catch (reason) {
      setTaskMessage((tr ? "Plan analizi başarısız: " : "Plan analysis failed: ") + String(reason));
    } finally {
      setTaskBusy(false);
    }
  };

  const approveTaskPlan = async () => {
    if (!taskDetail || !orchestration?.plan) return;
    setTaskBusy(true);
    setDetailMessage(null);
    try {
      const result = await invoke<OrchestrationState>("task_approve_plan", {
        taskId: taskDetail.task_id, planId: orchestration.plan.plan_id,
      });
      setOrchestration(result);
      setDetailMessage(tr
        ? "Plan onaylandı. Bu işlem kod çalıştırmaz veya dosya değiştirmez."
        : "Plan approved. This does not run code or change files.");
    } catch (reason) {
      setDetailMessage((tr ? "Plan onayı başarısız: " : "Plan approval failed: ") + String(reason));
    } finally {
      setTaskBusy(false);
    }
  };

  const consultTaskPlan = async () => {
    if (!taskDetail || !orchestration?.plan || !taskWorkspace.trim()) return;
    setTaskBusy(true);
    setConsultantReview(null);
    setConsultantUsage(null);
    setDetailMessage(null);
    try {
      const result = await invoke<{
        review: Record<string, unknown>;
        run: { outcome?: Record<string, unknown> };
      }>("task_consult_plan", {
        taskId: taskDetail.task_id,
        planId: orchestration.plan.plan_id,
        workspace: taskWorkspace.trim(),
        provider: consultantProvider,
      });
      setConsultantReview(result.review);
      const usage = result.run.outcome?.consultant_usage;
      setConsultantUsage(usage && typeof usage === "object" ? usage as Record<string, unknown> : null);
      setDetailMessage(tr ? "Consultant incelemesi tamamlandı; salt okunur tavsiyedir." : "Consultant review completed; it is read-only advice.");
    } catch (reason) {
      setDetailMessage((tr ? "Consultant incelemesi başarısız: " : "Consultant review failed: ") + String(reason));
    } finally {
      setTaskBusy(false);
    }
  };

  const executeApprovedTask = async () => {
    if (!taskDetail || !orchestration?.plan || !taskWorkspace.trim()) return;
    setTaskBusy(true);
    setDetailMessage(null);
    try {
      const result = await invoke<{ accepted: boolean; run: Record<string, unknown>; task: { status: string } }>("task_execute", {
        taskId: taskDetail.task_id,
        planId: orchestration.plan.plan_id,
        workspace: taskWorkspace.trim(),
      });
      setDetailMessage(tr
        ? `Executor baÅŸladÄ±: ${result.task.status}. GÃ¶rev Ã§alÄ±ÅŸÄ±rken durum ve olaylar yenilenecek.`
        : `Executor started: ${result.task.status}. Status and events will refresh while it runs.`);
      await refreshExecutionState(taskDetail.task_id);
    } catch (reason) {
      setDetailMessage((tr ? "Executor baÅŸlatÄ±lamadÄ±: " : "Executor could not start: ") + String(reason));
    } finally {
      setTaskBusy(false);
    }
  };

  const cancelExecutor = async () => {
    if (!taskDetail) return;
    setTaskBusy(true);
    try {
      await invoke("task_cancel_execution", { taskId: taskDetail.task_id });
      setDetailMessage(tr ? "Ä°ptal istendi; sÃ¼reÃ§ sonuÃ§lanÄ±nca durum gÃ¼ncellenecek." : "Cancellation requested; status will update after shutdown completes.");
    } catch (reason) {
      setDetailMessage((tr ? "Ä°ptal isteÄŸi baÅŸarÄ±sÄ±z: " : "Cancellation request failed: ") + String(reason));
    } finally {
      setTaskBusy(false);
    }
  };

  const runLocal = async () => {
    setLocalBusy(true);
    setLocalMessage(null);
    setLocalResult(null);
    try {
      const result = await invoke<LocalResult>("local_generate", {
        model: localModel, prompt: localPrompt, maxOutputTokens: 512,
      });
      setLocalResult(result);
      setLocalMessage(result.truncated ? "Local response reached its display limit." : "Completed on the selected local model.");
    } catch {
      setLocalMessage("Local request failed. No cloud fallback was attempted.");
    } finally {
      setLocalBusy(false);
    }
  };

  const saveMemory = async () => {
    setMemoryBusy(true);
    setMemoryMessage(null);
    try {
      await invoke("memory_save", {
        scopeType: memoryScope, scopeId: memoryScopeId, content: memoryContent,
        provenance: "user-confirmed", consent: memoryConsent,
      });
      setMemoryContent("");
      setMemoryConsent(false);
      setMemoryMessage("Memory saved locally in SQLite.");
    } catch {
      setMemoryMessage("Memory was not saved. Check the scope and explicit consent.");
    } finally {
      setMemoryBusy(false);
    }
  };

  const searchMemory = async () => {
    setMemoryBusy(true);
    setMemoryMessage(null);
    try {
      const result = await invoke<{ items: MemoryItem[]; source: string; mem0: string }>("memory_search", {
        query: memoryQuery, scopeType: memoryScope, scopeId: memoryScopeId, complexity: "simple",
      });
      setMemoryItems(result.items);
      setMemoryMessage(`Found ${result.items.length} scoped results from ${result.source}; Mem0 is ${result.mem0}.`);
    } catch {
      setMemoryItems([]);
      setMemoryMessage("Memory search failed. No external memory service was contacted.");
    } finally {
      setMemoryBusy(false);
    }
  };

  const selectVault = async () => {
    setMemoryBusy(true);
    try {
      const result = await invoke<{ path: string }>("memory_set_obsidian_vault", { path: memoryVaultPath });
      setMemoryVaultPath(result.path);
      setMemoryMessage("Obsidian vault selected. Existing notes are not modified automatically.");
    } catch {
      setMemoryMessage("Vault path must point to an existing folder.");
    } finally {
      setMemoryBusy(false);
    }
  };

  const exportMemory = async (memoryId: string) => {
    setMemoryBusy(true);
    try {
      await invoke("memory_export", { memoryId });
      setMemoryMessage("Memory exported as a new Markdown note. Existing files are never overwritten.");
    } catch {
      setMemoryMessage("Export failed; existing vault files were left unchanged.");
    } finally {
      setMemoryBusy(false);
    }
  };

  const saveMem0Credential = async () => {
    setMemoryBusy(true);
    try {
      await invoke("mem0_save_credential", { credential: mem0Credential });
      setMem0Credential("");
      setMem0Configured(true);
      setMemoryMessage("Mem0 credential saved in Windows protected storage.");
    } catch {
      setMemoryMessage("Mem0 credential could not be saved.");
    } finally {
      setMemoryBusy(false);
    }
  };

  const searchMem0 = async () => {
    setMemoryBusy(true);
    setMem0Items([]);
    try {
      const result = await invoke<{ items: Mem0Result[] }>("mem0_search", {
        query: memoryQuery, scopeType: memoryScope, scopeId: memoryScopeId,
        consentToRemote: mem0Consent,
      });
      setMem0Items(result.items);
      setMemoryMessage(`Mem0 returned ${result.items.length} remote results for this consented query.`);
    } catch {
      setMemoryMessage("Mem0 search failed. Local SQLite memory remains available; no alternate cloud was contacted.");
    } finally {
      setMemoryBusy(false);
    }
  };

  const deleteMem0Credential = async () => {
    setMemoryBusy(true);
    try {
      await invoke("mem0_delete_credential");
      setMem0Configured(false);
      setMem0Items([]);
      setMemoryMessage("Mem0 credential removed.");
    } catch {
      setMemoryMessage("Mem0 credential could not be removed.");
    } finally {
      setMemoryBusy(false);
    }
  };

  const saveOmniCredential = async () => {
    setOmniBusy(true);
    setOmniMessage(null);
    try {
      await invoke("omniroute_save_credential", { credential: omniCredential });
      setOmniCredential("");
      setOmniHealth((current) => current
        ? { ...current, credential_configured: true }
        : { credential_configured: true, health: { status: "unknown", version: null } });
      setOmniMessage("Credential saved in Windows protected storage.");
    } catch {
      setOmniMessage("Credential could not be saved. Check its format and local backend status.");
    } finally {
      setOmniBusy(false);
    }
  };

  const loadOmniModels = async () => {
    setOmniBusy(true);
    setOmniMessage(null);
    try {
      const result = await invoke<OmniRouteModelResponse>("omniroute_models");
      setOmniModels(result.models);
      let preferredId = result.models.find((model) => model.id === profileModel && supportsProfile(model, profileName))?.id
        ?? result.models.find((model) => supportsProfile(model, profileName))?.id
        ?? "";
      setProfileModel(preferredId);
      try {
        const stored = await invoke<StoredRoutingProfile>("omniroute_get_profile", { profileName });
        const storedId = stored.preferred_model_ids.find((id) =>
          result.models.some((model) => model.id === id && supportsProfile(model, profileName)));
        if (storedId) preferredId = storedId;
        setProfileModel(preferredId);
        setProfileEffort(stored.reasoning_effort ?? "");
      } catch {
        setProfileEffort("");
      }
      setOmniMessage(`${result.models.length} models loaded from the authenticated catalog.`);
    } catch (reason) {
      setOmniModels([]);
      const detail = String(reason);
      setOmniMessage(detail.includes("401")
        ? "OmniRoute rejected the credential. Check it and save again."
        : "Model catalog could not be loaded. Check OmniRoute availability and authorization.");
    } finally {
      setOmniBusy(false);
    }
  };

  const eligibleModels = omniModels.filter((model) => supportsProfile(model, profileName));
  const selectedProfileModel = eligibleModels.find((model) => model.id === profileModel);

  const changeProfile = (value: RoutingProfileName) => {
    setProfileName(value);
    setProfileEffort("");
    setSelection(null);
    setProfileModel(omniModels.find((model) => supportsProfile(model, value))?.id ?? "");
  };

  const saveProfile = async () => {
    setOmniBusy(true);
    setOmniMessage(null);
    try {
      await invoke("omniroute_save_profile", {
        name: profileName,
        preferredModelIds: profileModel ? [profileModel] : [],
        reasoningEffort: profileEffort || null,
      });
      const result = await invoke<OmniRouteSelection>("omniroute_select_profile", {
        profileName,
      });
      setSelection(result);
      setOmniMessage("Profile saved and resolved against the live model catalog.");
    } catch {
      setSelection(null);
      setOmniMessage("Profile could not be resolved. Check its required capabilities and catalog access.");
    } finally {
      setOmniBusy(false);
    }
  };

  const deleteOmniCredential = async () => {
    setOmniBusy(true);
    setOmniMessage(null);
    try {
      await invoke("omniroute_delete_credential");
      setOmniModels([]);
      setOmniHealth((current) => current ? { ...current, credential_configured: false } : current);
      setOmniMessage("Stored credential deleted.");
    } catch {
      setOmniMessage("Stored credential could not be deleted.");
    } finally {
      setOmniBusy(false);
    }
  };

  return (
    <main className="shell">
      <aside className="rail" aria-label="Main navigation">
        <div className="brand-mark" aria-hidden="true">K</div>
        <div className="rail-caption">KARDO</div>
        <div className="rail-indicator" aria-hidden="true" />
      </aside>

      <section className="workspace">
        <header className="topbar">
          <div className="breadcrumb"><span>KARDO</span><span className="slash">/</span><strong>{tr ? "Genel Bakış" : "Overview"}</strong><span className="slash">·</span><span className="app-version">v{packageInfo.version}</span></div>
          <div className="topbar-actions">
            <div className="local-badge"><span className="local-dot" />{tr ? "Yerel çalışma alanı" : "Local workspace"}</div>
            <div className="locale-switch" role="group" aria-label={tr ? "Dil" : "Language"}>
              <button aria-pressed={locale === "en"} onClick={() => void changeLocale("en")}>EN</button>
              <button aria-pressed={locale === "tr"} onClick={() => void changeLocale("tr")}>TR</button>
            </div>
          </div>
        </header>

        <div className="content">
          <nav className="app-nav" aria-label={tr ? "Ana gezinme" : "Main navigation"}>
            <a href="#overview">{tr ? "Genel Bakış" : "Overview"}</a>
            <a href="#providers">{tr ? "Sağlayıcılar" : "Providers"}</a>
            <a href="#local-model">{tr ? "Yerel Model" : "Local model"}</a>
            <a href="#tasks">{tr ? "Görevler" : "Tasks"}</a>
            <a href="#agents">{tr ? "Ajanlar" : "Agents"}</a>
            <a href="#approvals">{tr ? "İzinler" : "Approvals"}</a>
            <a href="#environments">{tr ? "Ortamlar" : "Environments"}</a>
            <a href="#memory">{tr ? "Hafıza" : "Memory"}</a>
            <a href="#gemini-notebook">Gemini Notebook</a>
            <a href="#settings">{tr ? "Ayarlar" : "Settings"}</a>
          </nav>
          <h1>{tr ? <>İyi çalışma<br /><span>net bir planla başlar.</span></> : <>Good work starts with<br /><span>a clear plan.</span></>}</h1>
          <p className="intro">{tr
            ? "Yerel çalışma alanınız hazır. Görevler, izinler ve proje bağlamı KARDO'da yönetilir; yürütmede Codex kullanılır."
            : "Your local workspace is ready. Kardo keeps tasks, permissions, and project context together while Codex handles execution."}</p>

          <section className="status-card" id="overview" aria-labelledby="backend-heading">
            <div className="status-icon" aria-hidden="true">⌘</div>
            <div className="status-copy">
              <h2 id="backend-heading">{tr ? "Yerel backend" : "Local backend"}</h2>
              <p>{checking ? "Connecting to the private app service…" : connected ? `Connected · database schema ${backend.schema_version}` : error ?? "Backend is not available."}</p>
            </div>
            <span className={`status-pill ${connected ? "is-ready" : checking ? "is-pending" : "is-error"}`}>
              <span className="status-dot" />{connected ? "Ready" : checking ? "Starting" : "Offline"}
            </span>
          </section>

          {!connected && !checking && (
            <button className="retry-button" onClick={() => void checkBackend()}>
              Try again
            </button>
          )}

          <section className="integration" id="providers" aria-labelledby="omniroute-heading">
            <div className="integration-heading">
              <div>
                <h2 id="omniroute-heading">OmniRoute</h2>
                <p className="integration-copy">
                  {omniHealth
                    ? `Credential ${omniHealth.credential_configured ? "configured" : "not configured"}.`
                    : "Connect to the loopback service and inspect its authenticated model catalog."}
                </p>
              </div>
              <span className={`status-pill ${omniHealth?.health.status === "healthy" ? "is-ready" : omniBusy ? "is-pending" : "is-error"}`}>
                <span className="status-dot" />{omniBusy ? "Checking" : omniHealth?.health.status ?? "Unavailable"}
              </span>
            </div>
            <label className="credential-label" htmlFor="omniroute-credential">OmniRoute API credential</label>
            <div className="credential-row">
              <input
                id="omniroute-credential"
                type="password"
                autoComplete="new-password"
                value={omniCredential}
                onChange={(event) => setOmniCredential(event.target.value)}
                placeholder="Paste credential"
                spellCheck={false}
              />
              <button className="action-button primary" disabled={omniBusy || !omniCredential} onClick={() => void saveOmniCredential()}>
                Save securely
              </button>
            </div>
            <div className="integration-actions">
              <button className="action-button" disabled={omniBusy} onClick={() => void checkOmniRoute()}>Check service</button>
              <button className="action-button" disabled={omniBusy || !omniHealth?.credential_configured} onClick={() => void loadOmniModels()}>Load models</button>
              <button className="action-button danger" disabled={omniBusy || !omniHealth?.credential_configured} onClick={() => void deleteOmniCredential()}>Remove credential</button>
            </div>
            <div className="profile-controls" aria-labelledby="omniroute-management-heading">
              <h3 id="omniroute-management-heading">Provider management</h3>
              <p className="integration-copy">
                OmniRoute 3.8.53 requires an admin-scoped management credential for provider changes. Enter it separately; Kardo stores it with Windows DPAPI and never returns it to the interface. Inference credentials remain separate. Create an Access Token with admin scope in OmniRoute Settings → Access Tokens; this is currently a one-time OmniRoute-panel prerequisite. Before adding provider secrets, verify OmniRoute storage encryption is configured; Kardo cannot confirm or enable that setting on an externally managed service.
              </p>
              {!managementConfigured && <>
                <label className="credential-label" htmlFor="omniroute-management-key">Management access token</label>
                <div className="credential-row">
                  <input id="omniroute-management-key" type="password" autoComplete="new-password" value={managementCredential} onChange={(event) => setManagementCredential(event.target.value)} placeholder="Enter a management token (manage or admin scope)" spellCheck={false} />
                  <button className="action-button primary" disabled={omniBusy || !managementCredential} onClick={() => void saveManagementCredential()}>Verify and save</button>
                </div>
              </>}
              {managementConfigured && <div className="integration-actions">
                <span className="status-pill is-ready"><span className="status-dot" />Management connected</span>
                <button className="action-button" disabled={omniBusy} onClick={() => void refreshProviderConnections()}>Refresh accounts</button>
                <button className="action-button danger" disabled={omniBusy} onClick={() => void removeManagementCredential()}>Remove management access</button>
              </div>}
              {managementConfigured && <>
                <h3>{editingProviderId ? "Edit provider account" : "Add provider account"}</h3>
                <div className="profile-controls">
                  <label>Provider
                    <select value={providerKind} disabled={Boolean(editingProviderId)} onChange={(event) => {
                      const value = event.target.value as OmniRouteProviderKind;
                      setProviderKind(value);
                      setProviderUrl(value === "ollama-local" ? "http://localhost:11434/v1" : value === "nvidia" ? "https://integrate.api.nvidia.com/v1" : value === "openrouter" ? "https://openrouter.ai/api/v1" : value === "gemini" ? "https://generativelanguage.googleapis.com/v1beta/openai" : value === "vertex" ? "https://aiplatform.googleapis.com/v1" : "https://api.openai.com/v1");
                    }}>
                      <option value="openai">OpenAI API key</option>
                      <option value="gemini">Google AI Studio</option>
                      <option value="vertex">Google Vertex AI</option>
                      <option value="nvidia">NVIDIA NIM</option>
                      <option value="openrouter">OpenRouter</option>
                      <option value="ollama-local">Ollama local</option>
                    </select>
                  </label>
                  <label>Account name<input value={providerName} maxLength={120} onChange={(event) => setProviderName(event.target.value)} /></label>
                  <label>API base URL<input type="url" value={providerUrl} onChange={(event) => setProviderUrl(event.target.value)} /></label>
                  {providerKind !== "ollama-local" && <label>{editingProviderId ? "Rotate API key (optional)" : "API key"}<input type="password" autoComplete="new-password" value={providerApiKey} onChange={(event) => setProviderApiKey(event.target.value)} placeholder={editingProviderId ? "Leave blank to keep current key" : "Enter in this secure field"} spellCheck={false} /></label>}
                  {providerKind === "vertex" && <label>Vertex provider settings (JSON, optional)<textarea className="secret-input" autoComplete="off" value={providerSpecificJson} onChange={(event) => setProviderSpecificJson(event.target.value)} placeholder='{"projectId":"...","location":"..."}' rows={3} /></label>}
                  <div className="integration-actions">
                    <button className="action-button primary" disabled={omniBusy || !providerName.trim() || !providerUrl.trim() || (!editingProviderId && providerKind !== "ollama-local" && !providerApiKey)} onClick={() => void createProviderConnection()}>{editingProviderId ? "Save changes" : "Add account"}</button>
                    {editingProviderId && <button className="action-button" onClick={() => { setEditingProviderId(null); setProviderName(""); setProviderApiKey(""); setProviderSpecificJson(""); }}>Cancel edit</button>}
                  </div>
                </div>
                <p className="integration-copy">OmniRoute 3.8.53 direct API-key support is exposed here for OpenAI, Google AI Studio, Vertex, NVIDIA, OpenRouter and Ollama. Kardo checks same-provider masked keys before creation and rejects duplicates to protect existing accounts. Codex sign-in is available separately through the Codex connection section. GitHub Copilot provider OAuth is not available here; Antigravity is excluded because its terms prohibit third-party access.</p>
                <h3>Provider accounts</h3>
                {providerConnections.length === 0 ? <p className="integration-copy">No provider accounts are visible yet. Add an account above; existing OmniRoute accounts are never automatically changed.</p> : <ul className="model-list" aria-label="OmniRoute provider accounts">
                  {providerConnections.map((account) => <li key={account.id}>
                    <strong>{account.display_name}</strong>
                    <span>{account.provider} · {account.managed_by_kardo ? "managed in Kardo" : "existing OmniRoute account · read only"} · {account.isActive === false ? "inactive" : "active"}</span>
                    {providerModels[account.id]?.map((model) => <span key={model}>{model}</span>)}
                    <div className="integration-actions">
                      <button className="action-button" disabled={providerBusyId === account.id} onClick={() => void testProviderConnection(account)}>Test connection</button>
                      <button className="action-button" disabled={providerBusyId === account.id} onClick={() => void loadProviderModels(account)}>Load models</button>
                      {account.managed_by_kardo && <>
                        <button className="action-button" disabled={providerBusyId === account.id} onClick={() => editProviderConnection(account)}>Edit</button>
                        <button className="action-button danger" disabled={providerBusyId === account.id} onClick={() => void removeProviderConnection(account)}>Remove</button>
                      </>}
                      {!account.managed_by_kardo && <button className="action-button" disabled={providerBusyId === account.id} onClick={() => void adoptProviderConnection(account)}>Manage in Kardo</button>}
                    </div>
                  </li>)}
                </ul>}
              </>}
              {providerMessage && <p className="integration-message" role="status">{providerMessage}</p>}
            </div>
            {omniModels.length > 0 && (
              <div className="profile-controls">
                <label>
                  Routing profile
                  <select value={profileName} onChange={(event) => changeProfile(event.target.value as RoutingProfileName)}>
                    <option value="kardo-default">Default</option>
                    <option value="kardo-planner">Planner</option>
                    <option value="kardo-consultant">Consultant</option>
                    <option value="kardo-local">Local (Ollama)</option>
                  </select>
                </label>
                <label>
                  Discovered model
                  <select value={profileModel} onChange={(event) => setProfileModel(event.target.value)}>
                    <option value="">Choose a compatible model</option>
                    {eligibleModels.map((model) => <option key={model.id} value={model.id}>{model.id}</option>)}
                  </select>
                </label>
                {selectedProfileModel && selectedProfileModel.reasoning_efforts.length > 0 && (
                  <label>
                    Reasoning effort
                    <select value={profileEffort} onChange={(event) => setProfileEffort(event.target.value)}>
                      <option value="">Use provider default</option>
                      {selectedProfileModel.reasoning_efforts.map((effort) => <option key={effort} value={effort}>{effort}</option>)}
                    </select>
                  </label>
                )}
                <button className="action-button primary" disabled={omniBusy || !profileModel} onClick={() => void saveProfile()}>
                  Save profile and resolve model
                </button>
              </div>
            )}
            {omniMessage && <p className="integration-message" role="status">{omniMessage}</p>}
            {selection && <p className="selected-route" role="status">Selected for {selection.profile}: <strong>{selection.model.id}</strong></p>}
            {omniModels.length > 0 && (
              <ul className="model-list" aria-label="Discovered OmniRoute models">
                {omniModels.map((model) => (
                  <li key={model.id}>
                    <strong>{model.id}</strong>
                    <span>{[model.provider, model.capabilities.join(", ")].filter(Boolean).join(" / ")}</span>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section className="integration" id="local-model" aria-labelledby="local-agent-heading">
            <div className="integration-heading">
              <div>
                <h2 id="local-agent-heading">Local model</h2>
                <p className="integration-copy">
                  {localStatus
                    ? `Ollama ${localStatus.version} · ${localStatus.models.length} local models · Qwen ${localStatus.qwen_available ? "available" : "not installed"}.`
                    : "Optional Ollama access. Local-only requests never switch to a cloud provider."}
                </p>
              </div>
              <span className={`status-pill ${localStatus ? "is-ready" : localBusy ? "is-pending" : "is-error"}`}>
                <span className="status-dot" />{localBusy ? "Working" : localStatus?.status ?? "Unavailable"}
              </span>
            </div>
            <div className="integration-actions">
              <button className="action-button" disabled={localBusy || !connected} onClick={() => void checkLocal()}>Check local service</button>
            </div>
            {localStatus && (
              <div className="profile-controls local-controls">
                <label>
                  Installed local model
                  <select value={localModel} onChange={(event) => setLocalModel(event.target.value)}>
                    <option value="">Choose a local model</option>
                    {localStatus.models.map((model) => <option key={model} value={model}>{model}</option>)}
                  </select>
                </label>
                <label>
                  Local-only prompt
                  <textarea value={localPrompt} onChange={(event) => setLocalPrompt(event.target.value)} maxLength={100000} rows={3} />
                </label>
                <button className="action-button primary" disabled={localBusy || !localModel || !localPrompt.trim()} onClick={() => void runLocal()}>
                  Run locally
                </button>
              </div>
            )}
            {localMessage && <p className="integration-message" role="status">{localMessage}</p>}
            {localResult && <pre className="local-result">{localResult.response}</pre>}
          </section>
          <section className="integration" id="memory" aria-labelledby="memory-heading">
            <div className="integration-heading">
              <div>
                <h2 id="memory-heading">Memory</h2>
                <p className="integration-copy">Scoped SQLite memory is local by default. Mem0 is optional and currently not configured.</p>
              </div>
            </div>
            <div className="memory-controls">
              <label>
                Memory layer
                <select value={memoryScope} onChange={(event) => setMemoryScope(event.target.value)}>
                  <option value="global">Global</option>
                  <option value="project">Project</option>
                  <option value="agent">Agent</option>
                  <option value="preferences">User preferences</option>
                </select>
              </label>
              <label>
                Scope ID
                <input value={memoryScopeId} onChange={(event) => setMemoryScopeId(event.target.value)} maxLength={512} />
              </label>
              <label>
                Add memory (requires consent)
                <textarea value={memoryContent} onChange={(event) => setMemoryContent(event.target.value)} maxLength={4000} rows={2} />
              </label>
              <label className="consent-row">
                <input type="checkbox" checked={memoryConsent} onChange={(event) => setMemoryConsent(event.target.checked)} />
                Save this information to KARDO memory
              </label>
              <button className="action-button primary" disabled={memoryBusy || !memoryConsent || !memoryContent.trim()} onClick={() => void saveMemory()}>
                Save memory
              </button>
              <label>
                Search scoped memory
                <input value={memoryQuery} onChange={(event) => setMemoryQuery(event.target.value)} maxLength={2000} />
              </label>
              <button className="action-button" disabled={memoryBusy || !memoryQuery.trim()} onClick={() => void searchMemory()}>
                Search memory
              </button>
              <label>
                Existing Obsidian vault folder
                <input value={memoryVaultPath} onChange={(event) => setMemoryVaultPath(event.target.value)} maxLength={4096} placeholder="Select an existing folder path" />
              </label>
              <button className="action-button" disabled={memoryBusy || !memoryVaultPath.trim()} onClick={() => void selectVault()}>
                Select vault
              </button>
              <label>
                Optional Mem0 API key ({mem0Configured ? "configured" : "not configured"})
                <input type="password" autoComplete="new-password" value={mem0Credential} onChange={(event) => setMem0Credential(event.target.value)} maxLength={16384} />
              </label>
              <button className="action-button" disabled={memoryBusy || !mem0Credential} onClick={() => void saveMem0Credential()}>
                Save Mem0 key securely
              </button>
              <button className="action-button danger" disabled={memoryBusy || !mem0Configured} onClick={() => void deleteMem0Credential()}>
                Remove Mem0 key
              </button>
              <label className="consent-row">
                <input type="checkbox" checked={mem0Consent} onChange={(event) => setMem0Consent(event.target.checked)} />
                I consent to sending this search query to Mem0 Platform
              </label>
              <button className="action-button" disabled={memoryBusy || !mem0Configured || !mem0Consent || !memoryQuery.trim()} onClick={() => void searchMem0()}>
                Search Mem0 (remote)
              </button>
            </div>
            {memoryMessage && <p className="integration-message" role="status">{memoryMessage}</p>}
            {memoryItems.length > 0 && <ul className="model-list" aria-label="Memory search results">
              {memoryItems.map((item) => <li key={item.memory_id}>
                <div><strong>{item.scope_type}:{item.scope_id} · relevance {item.score}</strong><p>{item.content}</p><small>Source: {item.provenance}</small></div>
                <button className="action-button" disabled={memoryBusy} onClick={() => void exportMemory(item.memory_id)}>Export new note</button>
              </li>)}
            </ul>}
            {mem0Items.length > 0 && <ul className="model-list" aria-label="Mem0 remote search results">
              {mem0Items.map((item, index) => <li key={`${index}-${item.memory}`}>
                <div><strong>Mem0 · relevance {item.score ?? "unscored"}</strong><p>{item.memory}</p></div>
              </li>)}
            </ul>}
          </section>
          <section className="integration" id="github-copilot" aria-labelledby="github-copilot-heading">
            <div className="integration-heading"><div>
              <h2 id="github-copilot-heading">GitHub Copilot</h2>
              <p className="integration-copy">Official GitHub OAuth device authorization. Kardo stores the resulting user token with Windows DPAPI. The SDK test sends a short prompt with no project files or tools; its first run may download the official checksum-verified runtime and uses your Copilot plan.</p>
            </div><span className={`status-pill ${copilotOAuthStatus?.authorized ? "is-ready" : "is-pending"}`}>
              <span className="status-dot" />{copilotOAuthStatus?.authorized
                ? `Connected${copilotOAuthStatus.account_login ? ` · ${copilotOAuthStatus.account_login}` : ""}`
                : copilotOAuthStatus?.configured ? "Needs authorization" : "Not configured"}
            </span></div>
            <label className="credential-label" htmlFor="github-copilot-client-id">GitHub OAuth App client ID</label>
            <div className="credential-row">
              <input id="github-copilot-client-id" type="text" autoComplete="off" spellCheck={false}
                value={copilotOAuthClientId} onChange={(event) => setCopilotOAuthClientId(event.target.value)}
                placeholder="20-character client ID" maxLength={64} />
              <button className="action-button primary" disabled={copilotOAuthBusy || !copilotOAuthClientId.trim()}
                onClick={() => void saveCopilotOAuthClient()}>{tr ? "İstemci kimliğini kaydet" : "Save client ID"}</button>
            </div>
            <p className="integration-copy">Create your own GitHub OAuth App, enable Device Flow, and use its client ID here. Kardo does not reuse another app's OAuth client or credentials. GitHub account approval happens in the system browser.</p>
            <div className="integration-actions">
              <button className="action-button primary" disabled={copilotOAuthBusy || !copilotOAuthStatus?.configured}
                onClick={() => void startCopilotOAuth()}>{tr ? "GitHub hesabını bağla" : "Connect GitHub account"}</button>
              <button className="action-button" disabled={copilotOAuthBusy || !copilotOAuthUserCode}
                onClick={() => void pollCopilotOAuth()}>{tr ? "Yetkilendirmeyi denetle" : "Check authorization"}</button>
              <button className="action-button" disabled={copilotOAuthBusy || !copilotOAuthStatus?.authorized}
                onClick={() => void testCopilotSdk()}>{tr ? "SDK bağlantısını sına" : "Test SDK connection"}</button>
              <button className="action-button" disabled={copilotOAuthBusy}
                onClick={() => void invoke<CopilotOAuthStatus>("github_copilot_oauth_status").then(setCopilotOAuthStatus).catch((reason) => setCopilotOAuthMessage(String(reason)))}>
                {tr ? "Bağlantıyı yenile" : "Refresh status"}
              </button>
              <button className="action-button danger" disabled={copilotOAuthBusy || !copilotOAuthStatus?.configured}
                onClick={() => setConfirmCopilotDisconnect(true)}>{tr ? "Bağlantıyı kaldır" : "Disconnect"}</button>
            </div>
            {copilotOAuthUserCode && <p className="integration-message" role="status"><strong>GitHub code: {copilotOAuthUserCode}</strong></p>}
            {confirmCopilotDisconnect && <div className="approval-boundary" role="group" aria-label="Confirm GitHub Copilot disconnect">
              <p>This removes the locally stored GitHub token and OAuth client ID.</p>
              <button className="action-button danger" disabled={copilotOAuthBusy} onClick={() => void disconnectCopilotOAuth()}>Remove connection and token</button>
              <button className="action-button" disabled={copilotOAuthBusy} onClick={() => setConfirmCopilotDisconnect(false)}>Keep connected</button>
            </div>}
            {copilotOAuthMessage && <p className="integration-message" role="status">{copilotOAuthMessage}</p>}
          </section>
          <section className="integration" id="gemini-notebook" aria-labelledby="gemini-notebook-heading">
            <div className="integration-heading"><div>
              <h2 id="gemini-notebook-heading">Gemini Notebook</h2>
              <p className="integration-copy">Optional official Google integration. It uses the system browser, user OAuth with PKCE, and read-only notebook access. Preview currently supports personal Google accounts only.</p>
            </div><span className={`status-pill ${notebookStatus?.authorized ? "is-ready" : "is-pending"}`}>
              <span className="status-dot" />{notebookStatus?.authorized ? "Connected" : notebookStatus?.configured ? "Needs authorization" : "Not configured"}
            </span></div>
            <label className="credential-label" htmlFor="gemini-notebook-client-id">Google OAuth Desktop client ID</label>
            <div className="credential-row">
              <input id="gemini-notebook-client-id" type="text" autoComplete="off" spellCheck={false}
                value={notebookClientId} onChange={(event) => setNotebookClientId(event.target.value)}
                placeholder="...apps.googleusercontent.com" maxLength={320} />
              <button className="action-button primary" disabled={notebookBusy || !notebookClientId.trim()}
                onClick={() => void saveNotebookClient()}>{tr ? "Kimliği kaydet" : "Save client ID"}</button>
            </div>
            <p className="integration-copy">Create a Desktop OAuth client and enable the Gemini Notebook API in your own Google Cloud project. KARDO does not create projects, enable APIs, or accept an API key for this service.</p>
            <div className="integration-actions">
              <button className="action-button primary" disabled={notebookBusy || !notebookStatus?.configured}
                onClick={() => void connectNotebook()}>{tr ? "Google hesabını bağla" : "Connect Google account"}</button>
              <button className="action-button" disabled={notebookBusy} onClick={() => void invoke<NotebookStatus>("gemini_notebook_status").then(setNotebookStatus).catch((reason) => setNotebookMessage(String(reason)))}>
                {tr ? "Bağlantıyı denetle" : "Check connection"}
              </button>
              <button className="action-button" disabled={notebookBusy || !notebookStatus?.authorized} onClick={() => void loadNotebooks()}>
                {tr ? "Defterleri listele" : "List notebooks"}
              </button>
              <button className="action-button danger" disabled={notebookBusy || !notebookStatus?.configured} onClick={() => setConfirmNotebookDisable(true)}>
                {tr ? "Bağlantıyı kaldır" : "Disconnect"}
              </button>
            </div>
            {confirmNotebookDisable && <div className="approval-boundary" role="group" aria-label="Confirm disconnect">
              <p>This removes the locally stored refresh token and OAuth client ID.</p>
              <button className="action-button danger" disabled={notebookBusy} onClick={() => void disableNotebook()}>Remove connection and token</button>
              <button className="action-button" disabled={notebookBusy} onClick={() => setConfirmNotebookDisable(false)}>Keep connected</button>
            </div>}
            {notebookMessage && <p className="integration-message" role="status">{notebookMessage}</p>}
            {notebooks.length > 0 && <ul className="model-list" aria-label="Gemini Notebook notebooks">
              {notebooks.map((notebook) => <li key={notebook.name ?? notebook.displayName}>
                <div><strong>{notebook.displayName ?? notebook.name ?? "Notebook"}</strong>{notebook.description && <p>{notebook.description}</p>}</div>
              </li>)}
            </ul>}
          </section>
          <section className="integration" id="tasks" aria-labelledby="tasks-heading">
            <div className="integration-heading">
              <div>
                <h2 id="tasks-heading">{tr ? "Görevler" : "Tasks"}</h2>
                <p className="integration-copy">{tr ? "Görevler yerel backend'de saklanır. Oluşturmak yürütmeye onay vermez." : "Tasks are stored by the local backend. Creating a task does not approve execution."}</p>
              </div>
            </div>
            <div className="task-form">
              <label>{tr ? "Başlık" : "Title"}<input value={taskTitle} onChange={(event) => setTaskTitle(event.target.value)} maxLength={500} /></label>
              <label>{tr ? "İstek" : "Request"}<textarea value={taskPrompt} onChange={(event) => setTaskPrompt(event.target.value)} maxLength={500000} rows={3} /></label>
              <label>{tr ? "Beklenen dosya (isteğe bağlı, çalışma alanına göre)" : "Expected file (optional, relative to workspace)"}<input value={expectedArtifactPath} onChange={(event) => setExpectedArtifactPath(event.target.value)} maxLength={512} placeholder="result.txt" /></label>
              <label>{tr ? "Beklenen SHA-256" : "Expected SHA-256"}<input value={expectedArtifactSha256} onChange={(event) => setExpectedArtifactSha256(event.target.value)} maxLength={64} placeholder={tr ? "64 onaltılık karakter" : "64 hexadecimal characters"} /></label>
              <label>{tr ? "Proje çalışma alanı (tam yol)" : "Project workspace (absolute path)"}<input value={taskWorkspace} onChange={(event) => setTaskWorkspace(event.target.value)} maxLength={4096} placeholder={tr ? "Örn. E:\\Projects\\Example" : "e.g. E:\\Projects\\Example"} /></label>
              <label>{tr ? "Planner model grubu" : "Planner model group"}
                <div className="task-model-picker">
                  <button type="button" className="task-model-picker-trigger" aria-haspopup="listbox" aria-expanded={plannerGroupOpen} onClick={() => setPlannerGroupOpen((open) => !open)}>
                    {plannerModelGroup === "codex-app-server" ? "Codex App Server" : `OmniRoute / ${plannerModelGroup}`}
                  </button>
                  {plannerGroupOpen && <div className="task-model-picker-options" role="listbox" aria-label={tr ? "Planner model grubu" : "Planner model group"}>
                    {([
                      ["codex-app-server", "Codex App Server"],
                      ["kardo-default", "OmniRoute / kardo-default"],
                      ["kardo-planner", "OmniRoute / kardo-planner"],
                      ["kardo-consultant", "OmniRoute / kardo-consultant"],
                      ["kardo-local", "OmniRoute / kardo-local"],
                    ] as const).map(([value, label]) => <button key={value} type="button" role="option" aria-selected={plannerModelGroup === value} disabled={value !== "codex-app-server" && !omniHealth?.credential_configured} onClick={() => { setPlannerModelGroup(value); setPlannerGroupOpen(false); }}>{label}</button>)}
                  </div>}
                </div>
              </label>
              <p className="integration-copy">{tr
                ? "Seçilen grup Planner analizini yönlendirir. Kod yürütmesi onaydan sonra Codex App Server üzerinden yapılır."
                : "The selected group routes Planner analysis. Approved code execution remains on Codex App Server."}</p>
              <div className="integration-actions">
                <button className="action-button primary" disabled={taskBusy || !taskTitle.trim() || !taskPrompt.trim()} onClick={() => void createTask()}>{tr ? "Görev oluştur" : "Create task"}</button>
                <button className="action-button" disabled={taskBusy} onClick={() => void loadTasks()}>{tr ? "Yenile" : "Refresh"}</button>
              </div>
            </div>
            {taskMessage && <p className="integration-message" role="status">{taskMessage}</p>}
            <ul className="model-list" aria-label={tr ? "Görev listesi" : "Task list"}>
              {tasks.map((task) => <li key={task.task_id}>
                <div><strong>{task.request.title ?? task.task_id}</strong><p>{task.status} · {task.task_id}</p></div>
                <div className="integration-actions">
                  <button className="action-button" disabled={taskBusy} onClick={() => void showTaskDetails(task.task_id)}>{tr ? "Kayıtları aç" : "View logs"}</button>
                  <button className="action-button" disabled={taskBusy || !taskWorkspace.trim()} onClick={() => void analyzeTask(task.task_id, task.request.model_group ?? "codex-app-server")}>{tr ? "Seçilen grupla planla" : "Analyze with selected group"}</button>
                  <button className="action-button" disabled={taskBusy} onClick={() => void loadTokenUsage(task.task_id)}>{tr ? "Token kullanımı" : "Token usage"}</button>
                </div>
              </li>)}
              {tasks.length === 0 && <li>{tr ? "Henüz görev yok." : "No tasks yet."}</li>}
            </ul>
            {tokenUsage && <pre className="local-result">{JSON.stringify(tokenUsage, null, 2)}</pre>}
            {detailMessage && <p className="integration-message" role="alert">{detailMessage}</p>}
            {taskDetail && <div className="event-log" aria-label={tr ? "Görev olay kayıtları" : "Task event log"}>
              <h3>{taskDetail.request.title ?? taskDetail.task_id} · {tr ? "Olay günlüğü" : "Event log"}</h3>
              {taskDetail.events.length === 0
                ? <p>{tr ? "Henüz kayıtlı olay yok." : "No events have been recorded."}</p>
                : taskDetail.events.map((event) => <article key={event.sequence}>
                  <strong>{event.event_type}</strong>
                  <span>{event.from_status ?? "—"} → {event.to_status ?? "—"}</span>
                  <time dateTime={new Date(event.occurred_at * 1000).toISOString()}>{new Date(event.occurred_at * 1000).toLocaleString(locale)}</time>
                </article>)}
            </div>}
          </section>

          <section className="integration" id="agents" aria-labelledby="agents-heading">
            <div className="integration-heading"><div>
              <h2 id="agents-heading">{tr ? "Ajan rolleri" : "Agent roles"}</h2>
              <p className="integration-copy">{tr ? "Planner ve Consultant salt okunur çalışır. Executor yalnızca onaylı plan ve ayrı tek kullanımlık görev onayıyla, seçili çalışma alanında ve ağ erişimi olmadan çalışır." : "Planner and Consultant are read-only. Executor runs only an approved plan after a separate one-use task approval, in the selected workspace without network access."}</p>
            </div></div>
            <p className="integration-message" role="status">
              {tr ? "Codex bağlantısı" : "Codex connection"}: {codexAuth?.status ?? (tr ? "denetlenmedi" : "unchecked")}
              {codexAuth?.account_type ? ` · ${codexAuth.account_type}` : ""}
            </p>
            {codexAuthMessage && <p className="integration-message" role="status">{codexAuthMessage}</p>}
            <div className="integration-actions">
              <button className="action-button" disabled={!connected || taskBusy} onClick={() => void checkCodexAuth()}>{tr ? "Codex durumunu denetle" : "Check Codex status"}</button>
              {codexAuth?.status !== "connected" && <button className="action-button primary" disabled={!connected || taskBusy} onClick={() => void connectCodex()}>{tr ? "Codex'e bağlan" : "Connect Codex"}</button>}
            </div>
            <ul className="model-list">
              <li><div><strong>Executor</strong><p>{tr ? "Yalnızca görev çalışma alanına yazabilir; ağ erişimi kapalıdır." : "May write only within the task workspace; network access is disabled."}</p></div><span>{tr ? "Codex oturumunda" : "Codex session"}</span></li>
              <li><div><strong>Consultant</strong><p>{tr ? "Salt okunur inceleme; yapılandırılmış bulgular." : "Read-only review with structured findings."}</p></div><span>{tr ? "Codex oturumunda" : "Codex session"}</span></li>
            </ul>
            {orchestration && <p className="integration-message" role="status">{tr ? "Seçili görev planlayıcı rolü" : "Selected task planner role"}: {orchestration.planner_role} · {orchestration.state}</p>}
          </section>

          <section className="integration" id="approvals" aria-labelledby="approvals-heading">
            <div className="integration-heading"><div>
              <h2 id="approvals-heading">{tr ? "Onay durumu" : "Approval status"}</h2>
              <p className="integration-copy">{tr ? "Plan onayından sonra ayrı yürütme eylemi gereklidir. Komut izinleri yalnızca etkin tek kullanımlık Executor onayı ve aynı çalışma alanı içindeyse verilir." : "Execution requires a separate action after plan approval. Command approvals are granted only under the active one-use Executor approval and within its workspace."}</p>
            </div></div>
            {taskDetail && <p className="integration-message" role="status">
              {tr ? "Görev" : "Task"}: {taskDetail.request.title ?? taskDetail.task_id} · {orchestration
                ? `${orchestration.state}${orchestration.plan ? ` · plan ${orchestration.plan.status}` : ""}`
                : (tr ? "Yürütme planı başlatılmadı veya bulunamadı." : "No execution plan started or available.")}
            </p>}
            {orchestration?.plan && <div className="event-log" aria-label={tr ? "Önerilen plan" : "Proposed plan"}>
              <h3>{orchestration.plan.title}</h3>
              <p>{orchestration.plan.summary}</p>
              {orchestration.plan.steps.map((step) => <article key={step.id}>
                <strong>{step.title} · {step.kind}</strong>
                <span>{step.description}</span>
                <small>{tr ? "Bağımlılıklar" : "Dependencies"}: {step.depends_on.join(", ") || (tr ? "yok" : "none")}</small>
              </article>)}
            </div>}
            {taskDetail && orchestration?.plan && orchestration.state === "awaiting_approval" && <div className="profile-controls">
              <label>{tr ? "Consultant sağlayıcısı" : "Consultant provider"}
                <select value={consultantProvider} onChange={(event) => setConsultantProvider(event.target.value as "codex-app-server" | "omniroute")}>
                  <option value="codex-app-server">Codex App Server</option>
                  <option value="omniroute" disabled={!omniHealth?.credential_configured}>OmniRoute · kardo-consultant</option>
                </select>
              </label>
              <button className="action-button" disabled={taskBusy || !taskWorkspace.trim() || (consultantProvider === "omniroute" && !omniHealth?.credential_configured)} onClick={() => void consultTaskPlan()}>
                {tr ? "Consultant görüşü al" : "Request Consultant review"}
              </button>
            </div>}
            {consultantProvider === "omniroute" && taskDetail && orchestration?.state === "awaiting_approval" && <p className="integration-copy">{tr ? "OmniRoute sağlayıcınıza istek gönderilir. Ücret, yalnızca ağ geçidi doğrulanmış maliyet telemetrisi döndürürse gösterilir." : "This sends a request through your OmniRoute provider. Cost is shown only when the gateway returns verified cost telemetry."}</p>}
            {consultantReview && <pre className="local-result">{JSON.stringify(consultantReview, null, 2)}</pre>}
            {consultantUsage && <p className="integration-message" role="status">{tr ? "Consultant kullanım kanıtı" : "Consultant usage evidence"}: {JSON.stringify(consultantUsage)}</p>}
            {plannerUsage && <p className="integration-message" role="status">{tr ? "Planlayıcı maliyet/kullanım" : "Planner cost/usage"}: {JSON.stringify(plannerUsage)}</p>}
            {taskDetail && orchestration?.state === "awaiting_approval" && orchestration.plan?.status === "validated" && <button className="action-button primary" disabled={taskBusy} onClick={() => void approveTaskPlan()}>
              {tr ? "İncelenen planı onayla" : "Approve reviewed plan"}
            </button>}
            {taskDetail && orchestration?.state === "ready" && orchestration.plan?.status === "approved" && taskDetail.status === "queued" && <button className="action-button primary" disabled={taskBusy || !taskWorkspace.trim() || codexAuth?.status !== "connected"} onClick={() => void executeApprovedTask()}>
              {tr ? "Onaylı planı çalıştır" : "Execute approved plan"}
            </button>}
            {taskDetail?.status === "running" && <button className="action-button" disabled={taskBusy} onClick={() => void cancelExecutor()}>
              {tr ? "Executor'ı iptal et" : "Cancel Executor"}
            </button>}
            <p className="approval-boundary">{tr ? "Plan onayı yürütme izni vermez. Ayrı çalıştır eylemi plan, görev ve çalışma alanına bağlı tek kullanımlık EXECUTE onayı kullanır. App Server komut izni yalnızca aynı etkin Executor turu ve çalışma alanı için verilir; diğer izin istekleri reddedilir." : "Plan approval does not grant execution. The separate Execute action uses a one-use EXECUTE approval bound to the plan, task, and workspace. App Server command approval is granted only for that active Executor turn and workspace; all other requests are denied."}</p>
          </section>

          <section className="integration" id="environments" aria-labelledby="execution-heading">
            <div className="integration-heading">
              <div>
                <h2 id="execution-heading">{tr ? "Çalıştırma ortamları" : "Execution environments"}</h2>
                <p className="integration-copy">{tr ? "Sistem yalnızca mevcut ortamları denetler; kurulum veya servis başlatma yapmaz." : "Kardo checks available environments only; it does not install or start services."}</p>
              </div>
            </div>
            <div className="integration-actions">
              <button className="action-button" disabled={!connected} onClick={() => void checkExecution()}>{tr ? "Ortamları denetle" : "Check environments"}</button>
            </div>
            {execution && <p className="integration-message" role="status">
              Windows: {execution.windows ? "available" : "unavailable"} · Docker: {execution.docker_daemon ? "ready" : "unavailable"} · WSL distros: {execution.usable_wsl_distros.join(", ") || "none"}
            </p>}
            <div className="profile-controls execution-controls">
              <label>{tr ? "Tercih edilen ortam" : "Preferred environment"}
                <select value={preferredExecution} onChange={(event) => setPreferredExecution(event.target.value)}>
                  <option value="auto">Auto / Windows</option><option value="windows">Windows</option><option value="docker">Docker</option><option value="wsl">WSL</option>
                </select>
              </label>
              <label className="consent-row"><input type="checkbox" checked={requiresIsolation} onChange={(event) => setRequiresIsolation(event.target.checked)} />{tr ? "İzolasyon zorunlu" : "Require isolation"}</label>
              <button className="action-button primary" disabled={!connected} onClick={() => void selectExecution(preferredExecution, requiresIsolation)}>{tr ? "Ortamı seç" : "Select environment"}</button>
            </div>
            {executionMessage && <p className="integration-message" role="status">{executionMessage}</p>}
          </section>

          <section className="integration" id="settings" aria-labelledby="settings-heading">
            <div className="integration-heading"><div>
              <h2 id="settings-heading">{tr ? "Görünüm ayarları" : "Display settings"}</h2>
              <p className="integration-copy">{tr ? "Dil tercihi bu cihazda saklanır. Servis ayarları ilgili sağlayıcı ve hafıza bölümlerinde yönetilir." : "The language preference is stored on this device. Service settings are managed in their provider and memory sections."}</p>
            </div></div>
            <div className="locale-switch" role="group" aria-label={tr ? "Dil tercihi" : "Language preference"}>
              <button aria-pressed={locale === "en"} onClick={() => void changeLocale("en")}>English</button>
              <button aria-pressed={locale === "tr"} onClick={() => void changeLocale("tr")}>Türkçe</button>
            </div>
            <p className="integration-message" role="status">{localeMessage ?? (tr ? "Tercih yeniden açılışta korunur." : "The preference is preserved across restarts.")}</p>
          </section>
          <div className="footer-note"><span className="lock-icon" aria-hidden="true">◈</span> Credentials are stored securely in your Windows account. Services listen on this device only.</div>
        </div>
      </section>
    </main>
  );
}
