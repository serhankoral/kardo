use getrandom::fill as random_bytes;
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::fs::{self, File, OpenOptions};
use std::io::{self, BufRead, BufReader, Write};
use std::path::{Path, PathBuf};
use std::process::{Child, ChildStdin, Command, Stdio};
use std::sync::atomic::{AtomicBool, Ordering};
#[cfg(feature = "gui-lifecycle-probe")]
use std::sync::Arc;
use std::sync::{mpsc, Mutex};
use std::thread;
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};
use tauri::{Manager, RunEvent, State};
use ureq::Agent;

#[derive(Deserialize)]
struct ReadyMessage {
    event: String,
    port: u16,
}

struct BackendRuntime {
    child: Mutex<Child>,
    stdin: Mutex<ChildStdin>,
    shutdown_started: AtomicBool,
    shutdown_log_path: PathBuf,
    port: u16,
    token: String,
    #[cfg(feature = "gui-lifecycle-probe")]
    test_shutdown_exit_code: Arc<Mutex<Option<i32>>>,
    #[cfg(feature = "gui-lifecycle-probe")]
    test_shutdown_command_sent: Arc<std::sync::atomic::AtomicBool>,
    #[cfg(feature = "gui-lifecycle-probe")]
    test_phase_log_path: Option<PathBuf>,
}

#[derive(Serialize, Deserialize)]
struct HealthResponse {
    status: String,
    schema_version: u32,
}

impl BackendRuntime {
    fn start(app_data_dir: &Path, resource_dir: &Path) -> Result<Self, String> {
        fs::create_dir_all(app_data_dir)
            .map_err(|error| format!("Could not prepare Kardo app data: {error}"))?;

        let mut token_bytes = [0u8; 32];
        random_bytes(&mut token_bytes)
            .map_err(|error| format!("Could not create the per-run backend token: {error}"))?;
        let token = token_bytes
            .iter()
            .map(|byte| format!("{byte:02x}"))
            .collect::<String>();

        let (executable, backend_dir) = backend_command_paths(resource_dir)?;
        let shutdown_log_path = app_data_dir.join("backend-lifecycle.jsonl");
        let mut command = Command::new(executable);
        command
            .current_dir(&backend_dir)
            .env_clear()
            .env("KARDO_API_TOKEN", &token)
            .env("KARDO_DATABASE_PATH", app_data_dir.join("kardo.sqlite3"))
            .env("PYTHONNOUSERSITE", "1")
            .env("PYTHONUTF8", "1")
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::null());
        #[cfg(debug_assertions)]
        command.args(["-m", "kardo_backend"]);
        command.args(["--port", "0"]);
        // These user paths locate the official Codex CLI and reject overlap with global auth data.
        for variable in [
            "PATH",
            "SystemRoot",
            "WINDIR",
            "TEMP",
            "TMP",
            "LOCALAPPDATA",
            "APPDATA",
            "USERPROFILE",
        ] {
            if let Some(value) = std::env::var_os(variable) {
                command.env(variable, value);
            }
        }
        let codex_runtime_dir = resource_dir.join("codex-runtime");
        if codex_runtime_dir.is_dir() {
            command.env("KARDO_CODEX_RUNTIME_DIR", codex_runtime_dir);
        }

        let mut child = command
            .spawn()
            .map_err(|error| format!("Could not start the local backend: {error}"))?;
        let stdin = child
            .stdin
            .take()
            .ok_or_else(|| "Backend control pipe was not created".to_owned())?;
        let stdout = child
            .stdout
            .take()
            .ok_or_else(|| "Backend readiness pipe was not created".to_owned())?;
        let (sender, receiver) = mpsc::channel();
        thread::spawn(move || {
            let mut reader = BufReader::new(stdout);
            let mut first_line = String::new();
            let result = match reader.read_line(&mut first_line) {
                Ok(_) => serde_json::from_str::<ReadyMessage>(&first_line)
                    .map_err(|error| format!("Invalid backend readiness message: {error}")),
                Err(error) => Err(format!("Could not read backend readiness: {error}")),
            };
            let _ = sender.send(result);
            let _ = io::copy(&mut reader, &mut io::sink());
        });

        let ready = match receiver.recv_timeout(Duration::from_secs(15)) {
            Ok(Ok(ready)) if ready.event == "ready" && ready.port != 0 => ready,
            Ok(Ok(_)) => {
                let _ = child.kill();
                let _ = child.wait();
                return Err("Backend sent an invalid readiness event".to_owned());
            }
            Ok(Err(error)) => {
                let _ = child.kill();
                let _ = child.wait();
                return Err(error);
            }
            Err(error) => {
                let _ = child.kill();
                let _ = child.wait();
                return Err(format!("Backend did not become ready in time: {error}"));
            }
        };

        #[cfg(feature = "gui-lifecycle-probe")]
        let test_shutdown_exit_code = Arc::new(Mutex::new(None));
        #[cfg(feature = "gui-lifecycle-probe")]
        let test_shutdown_command_sent = Arc::new(std::sync::atomic::AtomicBool::new(false));

        Ok(Self {
            child: Mutex::new(child),
            stdin: Mutex::new(stdin),
            shutdown_started: AtomicBool::new(false),
            shutdown_log_path,
            port: ready.port,
            token,
            #[cfg(feature = "gui-lifecycle-probe")]
            test_shutdown_exit_code,
            #[cfg(feature = "gui-lifecycle-probe")]
            test_shutdown_command_sent,
            #[cfg(feature = "gui-lifecycle-probe")]
            test_phase_log_path: None,
        })
    }

    fn health(&self) -> Result<HealthResponse, String> {
        let url = format!("http://127.0.0.1:{}/api/health", self.port);
        let authorization = format!("Bearer {}", self.token);
        let response = ureq::get(&url)
            .header("Authorization", &authorization)
            .call()
            .map_err(|error| format!("Local backend health request failed: {error}"))?;
        response
            .into_body()
            .read_json()
            .map_err(|error| format!("Local backend returned an invalid health response: {error}"))
    }

    fn api_request(
        &self,
        method: &str,
        path: &str,
        body: Option<serde_json::Value>,
    ) -> Result<serde_json::Value, String> {
        self.api_request_with_header(method, path, body, None)
    }

    fn api_request_with_header(
        &self,
        method: &str,
        path: &str,
        body: Option<serde_json::Value>,
        extra_header: Option<(&str, &str)>,
    ) -> Result<serde_json::Value, String> {
        let url = format!("http://127.0.0.1:{}{}", self.port, path);
        let authorization = format!("Bearer {}", self.token);
        let client = Agent::config_builder()
            .http_status_as_error(false)
            .build()
            .new_agent();
        let result = match (method, body) {
            ("GET", None) => client
                .get(&url)
                .header("Authorization", &authorization)
                .call(),
            ("POST", Some(value)) => {
                let request = client.post(&url).header("Authorization", &authorization);
                let request = if let Some((name, value)) = extra_header {
                    request.header(name, value)
                } else {
                    request
                };
                request.send_json(value)
            }
            ("POST", None) => client
                .post(&url)
                .header("Authorization", &authorization)
                .send_empty(),
            ("PUT", Some(value)) => client
                .put(&url)
                .header("Authorization", &authorization)
                .send_json(value),
            ("PATCH", Some(value)) => client
                .patch(&url)
                .header("Authorization", &authorization)
                .send_json(value),
            ("DELETE", None) => client
                .delete(&url)
                .header("Authorization", &authorization)
                .call(),
            _ => return Err("Unsupported local service request".to_owned()),
        }
        .map_err(|_| "Local Kardo service request failed".to_owned())?;
        let status = result.status().as_u16();
        if !(200..300).contains(&status) {
            let response: serde_json::Value = result
                .into_body()
                .read_json()
                .unwrap_or(serde_json::Value::Null);
            let reason = safe_backend_error_reason(&response);
            return Err(match reason {
                Some(reason) => format!("Local Kardo service returned HTTP {status} ({reason})"),
                None => format!("Local Kardo service returned HTTP {status}"),
            });
        }
        result
            .into_body()
            .read_json()
            .map_err(|_| "Local Kardo service returned an invalid response".to_owned())
    }

    #[cfg(feature = "gui-lifecycle-probe")]
    fn set_test_phase_log_path(&mut self, path: &Path) {
        self.test_phase_log_path = Some(path.to_owned());
    }

    fn shutdown(&self) {
        if self
            .shutdown_started
            .compare_exchange(false, true, Ordering::SeqCst, Ordering::SeqCst)
            .is_err()
        {
            return;
        }

        #[cfg(feature = "gui-lifecycle-probe")]
        let test_phase_log_path = self.test_phase_log_path.clone();
        let mut shutdown_sent = false;
        if let Ok(mut stdin) = self.stdin.lock() {
            let written = writeln!(stdin, "shutdown").is_ok();
            let flushed = stdin.flush().is_ok();
            shutdown_sent = written && flushed;
        }
        #[cfg(feature = "gui-lifecycle-probe")]
        {
            self.test_shutdown_command_sent
                .store(shutdown_sent, Ordering::SeqCst);
            if let Some(path) = &test_phase_log_path {
                let detail = format!("sent={shutdown_sent}");
                let _ =
                    write_gui_lifecycle_probe_phase(path, "backend_stdin_shutdown", Some(&detail));
            }
        }
        if let Ok(mut child) = self.child.lock() {
            let pid = child.id();
            let deadline = Instant::now() + Duration::from_secs(5);
            while Instant::now() < deadline {
                match child.try_wait() {
                    Ok(Some(status)) => {
                        write_backend_lifecycle_record(
                            &self.shutdown_log_path,
                            pid,
                            shutdown_sent,
                            status.code(),
                            false,
                        );
                        #[cfg(not(feature = "gui-lifecycle-probe"))]
                        let _ = status;
                        #[cfg(feature = "gui-lifecycle-probe")]
                        {
                            if let Ok(mut exit_code) = self.test_shutdown_exit_code.lock() {
                                *exit_code = status.code();
                            }
                            if let Some(path) = &test_phase_log_path {
                                let detail = status
                                    .code()
                                    .map(|code| format!("exit_code={code};forced=false"))
                                    .unwrap_or_else(|| "exit_code=unknown;forced=false".to_owned());
                                let _ = write_gui_lifecycle_probe_phase(
                                    path,
                                    "backend_process_exit",
                                    Some(&detail),
                                );
                            }
                        }
                        return;
                    }
                    Ok(None) => thread::sleep(Duration::from_millis(50)),
                    Err(_) => break,
                }
            }
            let forced_kill_requested = child.kill().is_ok();
            #[cfg(feature = "gui-lifecycle-probe")]
            if let Some(path) = &test_phase_log_path {
                let detail = format!("kill_succeeded={forced_kill_requested}");
                let _ = write_gui_lifecycle_probe_phase(
                    path,
                    "backend_forced_kill_requested",
                    Some(&detail),
                );
            }
            match child.wait() {
                Ok(status) => {
                    write_backend_lifecycle_record(
                        &self.shutdown_log_path,
                        pid,
                        shutdown_sent,
                        status.code(),
                        forced_kill_requested,
                    );
                    #[cfg(not(feature = "gui-lifecycle-probe"))]
                    let _ = status;
                    #[cfg(feature = "gui-lifecycle-probe")]
                    {
                        if let Ok(mut exit_code) = self.test_shutdown_exit_code.lock() {
                            *exit_code = status.code();
                        }
                        if let Some(path) = &test_phase_log_path {
                            let detail = status.code().map(|code| format!("exit_code={code};forced_kill_succeeded={forced_kill_requested}"))
                                .unwrap_or_else(|| format!("exit_code=unknown;forced_kill_succeeded={forced_kill_requested}"));
                            let _ = write_gui_lifecycle_probe_phase(
                                path,
                                "backend_process_exit",
                                Some(&detail),
                            );
                        }
                    }
                }
                Err(_) => write_backend_lifecycle_record(
                    &self.shutdown_log_path,
                    pid,
                    shutdown_sent,
                    None,
                    forced_kill_requested,
                ),
            }
        }
    }
}

fn write_backend_lifecycle_record(
    path: &Path,
    pid: u32,
    shutdown_stdin_sent: bool,
    exit_code: Option<i32>,
    forced: bool,
) {
    let timestamp_ms = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|duration| duration.as_millis())
        .unwrap_or_default();
    let record = serde_json::json!({
        "timestamp_unix_ms": timestamp_ms,
        "pid": pid,
        "shutdown_stdin_sent": shutdown_stdin_sent,
        "forced": forced,
        "exit_code": exit_code,
    });
    if let Ok(mut file) = OpenOptions::new().create(true).append(true).open(path) {
        if let Ok(line) = serde_json::to_string(&record) {
            let _ = writeln!(file, "{line}");
        }
    }
}

impl Drop for BackendRuntime {
    fn drop(&mut self) {
        self.shutdown();
    }
}

#[cfg(debug_assertions)]
fn backend_command_paths(_resource_dir: &Path) -> Result<(PathBuf, PathBuf), String> {
    let backend_dir = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../backend");
    let python = backend_dir.join(".venv/Scripts/python.exe");
    if !python.is_file() {
        return Err(format!(
            "Project-local Python environment is missing: {}",
            python.display()
        ));
    }
    Ok((python, backend_dir))
}

#[cfg(not(debug_assertions))]
fn backend_command_paths(resource_dir: &Path) -> Result<(PathBuf, PathBuf), String> {
    let executable = resource_dir.join("kardo-backend.exe");
    if !executable.is_file() {
        return Err(format!(
            "Packaged Kardo backend is missing: {}",
            executable.display()
        ));
    }
    verify_backend_sha256(&executable, env!("KARDO_BACKEND_SHA256"))?;
    Ok((executable, resource_dir.to_owned()))
}

fn verify_backend_sha256(path: &Path, expected: &str) -> Result<(), String> {
    let mut file = File::open(path)
        .map_err(|error| format!("Could not read packaged Kardo backend: {error}"))?;
    let mut hasher = Sha256::new();
    io::copy(&mut file, &mut hasher)
        .map_err(|error| format!("Could not hash packaged Kardo backend: {error}"))?;
    let actual = format!("{:x}", hasher.finalize());
    if actual != expected {
        return Err(format!(
            "Packaged Kardo backend SHA-256 mismatch (expected {expected}, got {actual})"
        ));
    }
    Ok(())
}

#[tauri::command]
fn backend_health(backend: State<'_, BackendRuntime>) -> Result<HealthResponse, String> {
    backend.health()
}

#[tauri::command]
fn omniroute_health(backend: State<'_, BackendRuntime>) -> Result<serde_json::Value, String> {
    backend.api_request("GET", "/api/omniroute/health", None)
}

#[tauri::command]
fn omniroute_save_credential(
    credential: String,
    backend: State<'_, BackendRuntime>,
) -> Result<serde_json::Value, String> {
    backend.api_request(
        "PUT",
        "/api/omniroute/credential",
        Some(serde_json::json!({ "credential": credential })),
    )
}

#[tauri::command]
fn omniroute_delete_credential(
    backend: State<'_, BackendRuntime>,
) -> Result<serde_json::Value, String> {
    backend.api_request("DELETE", "/api/omniroute/credential", None)
}

#[tauri::command]
fn omniroute_management_status(
    backend: State<'_, BackendRuntime>,
) -> Result<serde_json::Value, String> {
    backend.api_request("GET", "/api/omniroute/management/status", None)
}

#[tauri::command]
fn omniroute_management_save_credential(
    credential: String,
    backend: State<'_, BackendRuntime>,
) -> Result<serde_json::Value, String> {
    backend.api_request(
        "PUT",
        "/api/omniroute/management/credential",
        Some(serde_json::json!({ "credential": credential })),
    )
}

#[tauri::command]
fn omniroute_management_delete_credential(
    backend: State<'_, BackendRuntime>,
) -> Result<serde_json::Value, String> {
    backend.api_request("DELETE", "/api/omniroute/management/credential", None)
}

#[tauri::command]
fn omniroute_provider_connections(
    backend: State<'_, BackendRuntime>,
) -> Result<serde_json::Value, String> {
    backend.api_request("GET", "/api/omniroute/provider-connections", None)
}

#[tauri::command]
fn omniroute_provider_create(
    input: serde_json::Value,
    backend: State<'_, BackendRuntime>,
) -> Result<serde_json::Value, String> {
    backend.api_request("POST", "/api/omniroute/provider-connections", Some(input))
}

#[tauri::command]
fn omniroute_provider_adopt(
    connection_id: String,
    backend: State<'_, BackendRuntime>,
) -> Result<serde_json::Value, String> {
    validate_omniroute_connection_id(&connection_id)?;
    backend.api_request(
        "POST",
        &format!("/api/omniroute/provider-connections/{connection_id}/adopt"),
        Some(serde_json::json!({})),
    )
}

fn validate_omniroute_connection_id(connection_id: &str) -> Result<(), String> {
    if !connection_id.is_empty()
        && connection_id.len() <= 200
        && connection_id
            .chars()
            .all(|character| character.is_ascii_alphanumeric() || matches!(character, '-' | '_'))
    {
        Ok(())
    } else {
        Err("Invalid OmniRoute connection id".to_owned())
    }
}

#[tauri::command]
fn omniroute_provider_update(
    connection_id: String,
    input: serde_json::Value,
    backend: State<'_, BackendRuntime>,
) -> Result<serde_json::Value, String> {
    validate_omniroute_connection_id(&connection_id)?;
    backend.api_request(
        "PATCH",
        &format!("/api/omniroute/provider-connections/{connection_id}"),
        Some(input),
    )
}

#[tauri::command]
fn omniroute_provider_delete(
    connection_id: String,
    backend: State<'_, BackendRuntime>,
) -> Result<serde_json::Value, String> {
    validate_omniroute_connection_id(&connection_id)?;
    backend.api_request(
        "DELETE",
        &format!("/api/omniroute/provider-connections/{connection_id}"),
        None,
    )
}

#[tauri::command]
fn omniroute_provider_test(
    connection_id: String,
    backend: State<'_, BackendRuntime>,
) -> Result<serde_json::Value, String> {
    validate_omniroute_connection_id(&connection_id)?;
    backend.api_request(
        "POST",
        &format!("/api/omniroute/provider-connections/{connection_id}/test"),
        Some(serde_json::json!({})),
    )
}

#[tauri::command]
fn omniroute_provider_models(
    connection_id: String,
    backend: State<'_, BackendRuntime>,
) -> Result<serde_json::Value, String> {
    validate_omniroute_connection_id(&connection_id)?;
    backend.api_request(
        "GET",
        &format!("/api/omniroute/provider-connections/{connection_id}/models"),
        None,
    )
}

#[tauri::command]
fn omniroute_models(backend: State<'_, BackendRuntime>) -> Result<serde_json::Value, String> {
    backend.api_request("GET", "/api/omniroute/models", None)
}

#[tauri::command]
fn omniroute_save_profile(
    name: String,
    preferred_model_ids: Vec<String>,
    reasoning_effort: Option<String>,
    backend: State<'_, BackendRuntime>,
) -> Result<serde_json::Value, String> {
    if ![
        "kardo-default",
        "kardo-planner",
        "kardo-consultant",
        "kardo-local",
    ]
    .contains(&name.as_str())
    {
        return Err("Unknown OmniRoute profile".to_owned());
    }
    backend.api_request(
        "PUT",
        "/api/omniroute/profiles",
        Some(serde_json::json!({
            "name": name,
            "preferred_model_ids": preferred_model_ids,
            "reasoning_effort": reasoning_effort
        })),
    )
}

#[tauri::command]
fn omniroute_select_profile(
    profile_name: String,
    backend: State<'_, BackendRuntime>,
) -> Result<serde_json::Value, String> {
    if ![
        "kardo-default",
        "kardo-planner",
        "kardo-consultant",
        "kardo-local",
    ]
    .contains(&profile_name.as_str())
    {
        return Err("Unknown OmniRoute profile".to_owned());
    }
    backend.api_request(
        "GET",
        &format!("/api/omniroute/profiles/{profile_name}/selection"),
        None,
    )
}

#[tauri::command]
fn omniroute_get_profile(
    profile_name: String,
    backend: State<'_, BackendRuntime>,
) -> Result<serde_json::Value, String> {
    if ![
        "kardo-default",
        "kardo-planner",
        "kardo-consultant",
        "kardo-local",
    ]
    .contains(&profile_name.as_str())
    {
        return Err("Unknown OmniRoute profile".to_owned());
    }
    backend.api_request(
        "GET",
        &format!("/api/omniroute/profiles/{profile_name}"),
        None,
    )
}

#[tauri::command]
fn local_status(backend: State<'_, BackendRuntime>) -> Result<serde_json::Value, String> {
    backend.api_request("GET", "/api/local/status", None)
}

#[tauri::command]
fn local_generate(
    model: String,
    prompt: String,
    max_output_tokens: u32,
    backend: State<'_, BackendRuntime>,
) -> Result<serde_json::Value, String> {
    if model.trim().is_empty()
        || model.len() > 256
        || prompt.trim().is_empty()
        || prompt.len() > 100_000
        || !(1..=4096).contains(&max_output_tokens)
    {
        return Err("Invalid local generation request".to_owned());
    }
    backend.api_request(
        "POST",
        "/api/local/generate",
        Some(serde_json::json!({
            "model": model,
            "prompt": prompt,
            "max_output_tokens": max_output_tokens
        })),
    )
}

#[tauri::command]
fn memory_save(
    scope_type: String,
    scope_id: String,
    content: String,
    provenance: String,
    consent: bool,
    backend: State<'_, BackendRuntime>,
) -> Result<serde_json::Value, String> {
    backend.api_request(
        "POST",
        "/api/memory",
        Some(serde_json::json!({
            "scope_type": scope_type, "scope_id": scope_id, "content": content,
            "provenance": provenance, "consent": consent
        })),
    )
}

#[tauri::command]
fn memory_search(
    query: String,
    scope_type: String,
    scope_id: String,
    complexity: String,
    backend: State<'_, BackendRuntime>,
) -> Result<serde_json::Value, String> {
    backend.api_request(
        "POST",
        "/api/memory/search",
        Some(serde_json::json!({
            "query": query, "scope_type": scope_type, "scope_id": scope_id,
            "complexity": complexity
        })),
    )
}

#[tauri::command]
fn memory_set_obsidian_vault(
    path: String,
    backend: State<'_, BackendRuntime>,
) -> Result<serde_json::Value, String> {
    backend.api_request(
        "PUT",
        "/api/memory/obsidian/vault",
        Some(serde_json::json!({"path": path})),
    )
}

#[tauri::command]
fn memory_export(
    memory_id: String,
    backend: State<'_, BackendRuntime>,
) -> Result<serde_json::Value, String> {
    backend.api_request("POST", &format!("/api/memory/{memory_id}/export"), None)
}

#[tauri::command]
fn mem0_status(backend: State<'_, BackendRuntime>) -> Result<serde_json::Value, String> {
    backend.api_request("GET", "/api/memory/mem0/status", None)
}

#[tauri::command]
fn mem0_save_credential(
    credential: String,
    backend: State<'_, BackendRuntime>,
) -> Result<serde_json::Value, String> {
    backend.api_request(
        "PUT",
        "/api/memory/mem0/credential",
        Some(serde_json::json!({"credential": credential})),
    )
}

#[tauri::command]
fn mem0_delete_credential(backend: State<'_, BackendRuntime>) -> Result<serde_json::Value, String> {
    backend.api_request("DELETE", "/api/memory/mem0/credential", None)
}

#[tauri::command]
fn mem0_search(
    query: String,
    scope_type: String,
    scope_id: String,
    consent_to_remote: bool,
    backend: State<'_, BackendRuntime>,
) -> Result<serde_json::Value, String> {
    backend.api_request(
        "POST",
        "/api/memory/mem0/search",
        Some(serde_json::json!({
            "query": query, "scope_type": scope_type, "scope_id": scope_id,
            "consent_to_remote": consent_to_remote
        })),
    )
}

#[tauri::command]
fn tasks_list(backend: State<'_, BackendRuntime>) -> Result<serde_json::Value, String> {
    backend.api_request("GET", "/api/tasks?resource=project%3Akardo&limit=100", None)
}

fn encode_path_segment(value: &str) -> String {
    let mut encoded = String::new();
    for byte in value.bytes() {
        if byte.is_ascii_alphanumeric() || matches!(byte, b'-' | b'_' | b'.' | b'~') {
            encoded.push(byte as char);
        } else {
            encoded.push_str(&format!("%{byte:02X}"));
        }
    }
    encoded
}

#[tauri::command]
fn task_details(
    task_id: String,
    backend: State<'_, BackendRuntime>,
) -> Result<serde_json::Value, String> {
    if task_id.is_empty() || task_id.len() > 512 {
        return Err("Invalid task id".to_owned());
    }
    backend.api_request(
        "GET",
        &format!("/api/tasks/{}", encode_path_segment(&task_id)),
        None,
    )
}

#[tauri::command]
fn task_orchestration(
    task_id: String,
    backend: State<'_, BackendRuntime>,
) -> Result<serde_json::Value, String> {
    if task_id.is_empty() || task_id.len() > 512 {
        return Err("Invalid task id".to_owned());
    }
    backend.api_request(
        "GET",
        &format!("/api/tasks/{}/orchestration", encode_path_segment(&task_id)),
        None,
    )
}

#[tauri::command]
fn task_analyze(
    task_id: String,
    workspace: String,
    model_group: String,
    backend: State<'_, BackendRuntime>,
) -> Result<serde_json::Value, String> {
    if task_id.is_empty()
        || task_id.len() > 512
        || workspace.trim().is_empty()
        || workspace.len() > 4096
        || !matches!(
            model_group.as_str(),
            "codex-app-server"
                | "kardo-default"
                | "kardo-planner"
                | "kardo-consultant"
                | "kardo-local"
        )
    {
        return Err("Invalid task analysis request".to_owned());
    }
    backend.api_request(
        "POST",
        &format!(
            "/api/tasks/{}/orchestrator/analyze",
            encode_path_segment(&task_id)
        ),
        Some(serde_json::json!({"workspace": workspace, "model_group": model_group})),
    )
}

#[tauri::command]
fn task_consult_plan(
    task_id: String,
    plan_id: String,
    workspace: String,
    provider: String,
    backend: State<'_, BackendRuntime>,
) -> Result<serde_json::Value, String> {
    if task_id.is_empty()
        || task_id.len() > 512
        || plan_id.is_empty()
        || plan_id.len() > 512
        || workspace.trim().is_empty()
        || workspace.len() > 4096
        || !matches!(provider.as_str(), "codex-app-server" | "omniroute")
    {
        return Err("Invalid consultant request".to_owned());
    }
    backend.api_request(
        "POST",
        &format!(
            "/api/tasks/{}/orchestrator/consult/{}",
            encode_path_segment(&task_id),
            encode_path_segment(&plan_id)
        ),
        Some(serde_json::json!({"workspace": workspace, "provider": provider})),
    )
}

#[tauri::command]
fn task_approve_plan(
    task_id: String,
    plan_id: String,
    backend: State<'_, BackendRuntime>,
) -> Result<serde_json::Value, String> {
    if task_id.is_empty() || task_id.len() > 512 || plan_id.is_empty() || plan_id.len() > 512 {
        return Err("Invalid plan approval request".to_owned());
    }
    backend.api_request(
        "POST",
        &format!(
            "/api/tasks/{}/plans/{}/approve",
            encode_path_segment(&task_id),
            encode_path_segment(&plan_id)
        ),
        None,
    )
}

#[tauri::command]
fn task_execute(
    task_id: String,
    plan_id: String,
    workspace: String,
    backend: State<'_, BackendRuntime>,
) -> Result<serde_json::Value, String> {
    if task_id.is_empty()
        || task_id.len() > 512
        || plan_id.is_empty()
        || plan_id.len() > 512
        || workspace.trim().is_empty()
        || workspace.len() > 4096
    {
        return Err("Invalid executor request".to_owned());
    }
    backend.api_request(
        "POST",
        &format!(
            "/api/tasks/{}/orchestrator/execute",
            encode_path_segment(&task_id)
        ),
        Some(serde_json::json!({"plan_id": plan_id, "workspace": workspace})),
    )
}

#[tauri::command]
fn task_cancel_execution(
    task_id: String,
    backend: State<'_, BackendRuntime>,
) -> Result<serde_json::Value, String> {
    if task_id.is_empty() || task_id.len() > 512 {
        return Err("Invalid executor cancellation request".to_owned());
    }
    backend.api_request(
        "POST",
        &format!(
            "/api/tasks/{}/orchestrator/cancel",
            encode_path_segment(&task_id)
        ),
        Some(serde_json::json!({})),
    )
}

#[tauri::command]
fn codex_auth_status(backend: State<'_, BackendRuntime>) -> Result<serde_json::Value, String> {
    backend.api_request("GET", "/api/codex/auth", None)
}

#[tauri::command]
fn codex_login_start(backend: State<'_, BackendRuntime>) -> Result<serde_json::Value, String> {
    backend.api_request("POST", "/api/codex/auth/login", Some(serde_json::json!({})))
}

#[tauri::command]
fn task_create(
    title: String,
    prompt: String,
    expected_artifact_path: Option<String>,
    expected_artifact_sha256: Option<String>,
    model_group: String,
    idempotency_key: String,
    backend: State<'_, BackendRuntime>,
) -> Result<serde_json::Value, String> {
    if title.trim().is_empty()
        || title.len() > 500
        || prompt.trim().is_empty()
        || prompt.len() > 500_000
        || !matches!(
            model_group.as_str(),
            "codex-app-server"
                | "kardo-default"
                | "kardo-planner"
                | "kardo-consultant"
                | "kardo-local"
        )
        || idempotency_key.trim().is_empty()
        || idempotency_key.len() > 200
        || expected_artifact_path.is_some() != expected_artifact_sha256.is_some()
        || expected_artifact_path.as_ref().is_some_and(|path| {
            path.is_empty()
                || path.len() > 512
                || path.contains('\\')
                || path.starts_with('/')
                || path
                    .split('/')
                    .any(|part| part.is_empty() || part == "." || part == "..")
        })
        || expected_artifact_sha256.as_ref().is_some_and(|hash| {
            hash.len() != 64 || !hash.bytes().all(|byte| byte.is_ascii_hexdigit())
        })
    {
        return Err("Invalid task request".to_owned());
    }
    backend.api_request_with_header(
        "POST", "/api/tasks",
        Some(serde_json::json!({
            "resource": "project:kardo", "title": title, "prompt": prompt,
            "model_group": model_group, "dependencies": [],
            "expected_artifact": match (expected_artifact_path, expected_artifact_sha256) {
                (Some(path), Some(sha256)) => Some(serde_json::json!({"path": path, "sha256": sha256})),
                _ => None,
            }
        })),
        Some(("Idempotency-Key", &idempotency_key)),
    )
}

#[tauri::command]
fn execution_capabilities(backend: State<'_, BackendRuntime>) -> Result<serde_json::Value, String> {
    backend.api_request("GET", "/api/execution/capabilities", None)
}

#[tauri::command]
fn execution_select(
    preferred: String,
    requires_isolation: bool,
    backend: State<'_, BackendRuntime>,
) -> Result<serde_json::Value, String> {
    backend.api_request(
        "POST",
        "/api/execution/select",
        Some(serde_json::json!({
            "preferred": preferred, "requires_isolation": requires_isolation
        })),
    )
}

#[tauri::command]
fn token_usage(
    scope_type: String,
    scope_id: String,
    backend: State<'_, BackendRuntime>,
) -> Result<serde_json::Value, String> {
    if !["task", "agent", "model"].contains(&scope_type.as_str())
        || scope_id.is_empty()
        || scope_id.len() > 512
    {
        return Err("Invalid token usage scope".to_owned());
    }
    backend.api_request(
        "GET",
        &format!(
            "/api/tokens/usage/{}/{}",
            encode_path_segment(&scope_type),
            encode_path_segment(&scope_id)
        ),
        None,
    )
}

#[tauri::command]
fn get_locale(backend: State<'_, BackendRuntime>) -> Result<serde_json::Value, String> {
    backend.api_request("GET", "/api/settings/locale", None)
}

#[tauri::command]
fn set_locale(
    locale: String,
    backend: State<'_, BackendRuntime>,
) -> Result<serde_json::Value, String> {
    if !["en", "tr"].contains(&locale.as_str()) {
        return Err("Unsupported locale".to_owned());
    }
    backend.api_request(
        "PUT",
        "/api/settings/locale",
        Some(serde_json::json!({"locale": locale})),
    )
}

#[tauri::command]
fn gemini_notebook_status(backend: State<'_, BackendRuntime>) -> Result<serde_json::Value, String> {
    backend.api_request("GET", "/api/notebook/status", None)
}

#[tauri::command]
fn gemini_notebook_configure(
    client_id: String,
    backend: State<'_, BackendRuntime>,
) -> Result<serde_json::Value, String> {
    backend.api_request(
        "PUT",
        "/api/notebook/oauth-client",
        Some(serde_json::json!({"client_id": client_id})),
    )
}

#[tauri::command]
fn gemini_notebook_oauth_start(
    backend: State<'_, BackendRuntime>,
) -> Result<serde_json::Value, String> {
    backend.api_request(
        "POST",
        "/api/notebook/oauth/start",
        Some(serde_json::json!({})),
    )
}

#[tauri::command]
fn gemini_notebook_list(backend: State<'_, BackendRuntime>) -> Result<serde_json::Value, String> {
    backend.api_request("GET", "/api/notebook/notebooks?page_size=50", None)
}

#[tauri::command]
fn gemini_notebook_disable(
    backend: State<'_, BackendRuntime>,
) -> Result<serde_json::Value, String> {
    backend.api_request("DELETE", "/api/notebook/connection", None)
}

#[tauri::command]
fn github_copilot_oauth_status(
    backend: State<'_, BackendRuntime>,
) -> Result<serde_json::Value, String> {
    backend.api_request("GET", "/api/copilot/oauth/status", None)
}

#[tauri::command]
fn github_copilot_oauth_configure(
    backend: State<'_, BackendRuntime>,
    client_id: String,
) -> Result<serde_json::Value, String> {
    backend.api_request(
        "PUT",
        "/api/copilot/oauth-client",
        Some(serde_json::json!({ "client_id": client_id })),
    )
}

#[tauri::command]
fn github_copilot_oauth_start(
    backend: State<'_, BackendRuntime>,
) -> Result<serde_json::Value, String> {
    backend.api_request(
        "POST",
        "/api/copilot/oauth/start",
        Some(serde_json::json!({})),
    )
}

#[tauri::command]
fn github_copilot_oauth_poll(
    backend: State<'_, BackendRuntime>,
) -> Result<serde_json::Value, String> {
    backend.api_request(
        "POST",
        "/api/copilot/oauth/poll",
        Some(serde_json::json!({})),
    )
}

#[tauri::command]
fn github_copilot_oauth_disconnect(
    backend: State<'_, BackendRuntime>,
) -> Result<serde_json::Value, String> {
    backend.api_request("DELETE", "/api/copilot/oauth/connection", None)
}
#[tauri::command]
fn github_copilot_sdk_test(
    backend: State<'_, BackendRuntime>,
) -> Result<serde_json::Value, String> {
    backend.api_request("POST", "/api/copilot/sdk/test", Some(serde_json::json!({})))
}

#[tauri::command]
fn open_google_oauth_url(url: String) -> Result<(), String> {
    if url.len() > 8192
        || !url.starts_with("https://accounts.google.com/o/oauth2/v2/auth?")
        || url.chars().any(char::is_control)
    {
        return Err("Unsupported external URL".to_owned());
    }
    #[cfg(target_os = "windows")]
    {
        use std::os::windows::ffi::OsStrExt;
        let verb: Vec<u16> = std::ffi::OsStr::new("open")
            .encode_wide()
            .chain(Some(0))
            .collect();
        let target: Vec<u16> = std::ffi::OsStr::new(&url)
            .encode_wide()
            .chain(Some(0))
            .collect();
        #[link(name = "shell32")]
        unsafe extern "system" {
            fn ShellExecuteW(
                hwnd: *mut std::ffi::c_void,
                operation: *const u16,
                file: *const u16,
                parameters: *const u16,
                directory: *const u16,
                show_command: i32,
            ) -> isize;
        }
        let result = unsafe {
            ShellExecuteW(
                std::ptr::null_mut(),
                verb.as_ptr(),
                target.as_ptr(),
                std::ptr::null(),
                std::ptr::null(),
                1,
            )
        };
        if result <= 32 {
            return Err("Could not open the system browser".to_owned());
        }
        return Ok(());
    }
    #[cfg(not(target_os = "windows"))]
    Err("System browser opening is unsupported on this platform".to_owned())
}

#[tauri::command]
fn open_github_copilot_verification_url(url: String) -> Result<(), String> {
    if url != "https://github.com/login/device" {
        return Err("Unsupported external URL".to_owned());
    }
    #[cfg(target_os = "windows")]
    {
        use std::os::windows::ffi::OsStrExt;
        let verb: Vec<u16> = std::ffi::OsStr::new("open")
            .encode_wide()
            .chain(Some(0))
            .collect();
        let target: Vec<u16> = std::ffi::OsStr::new(&url)
            .encode_wide()
            .chain(Some(0))
            .collect();
        #[link(name = "shell32")]
        unsafe extern "system" {
            fn ShellExecuteW(
                hwnd: *mut std::ffi::c_void,
                operation: *const u16,
                file: *const u16,
                parameters: *const u16,
                directory: *const u16,
                show_command: i32,
            ) -> isize;
        }
        let result = unsafe {
            ShellExecuteW(
                std::ptr::null_mut(),
                verb.as_ptr(),
                target.as_ptr(),
                std::ptr::null(),
                std::ptr::null(),
                1,
            )
        };
        if result <= 32 {
            return Err("Could not open the system browser".to_owned());
        }
        return Ok(());
    }
    #[cfg(not(target_os = "windows"))]
    Err("System browser opening is unsupported on this platform".to_owned())
}

#[tauri::command]
fn open_codex_login_url(url: String) -> Result<(), String> {
    let allowed_origin =
        url.starts_with("https://auth.openai.com/") || url.starts_with("https://chatgpt.com/");
    if url.len() > 8192
        || !allowed_origin
        || url.contains('\\')
        || url
            .chars()
            .any(|character| character.is_control() || character.is_whitespace())
    {
        return Err("Unsupported external URL".to_owned());
    }
    #[cfg(target_os = "windows")]
    {
        use std::os::windows::ffi::OsStrExt;
        let verb: Vec<u16> = std::ffi::OsStr::new("open")
            .encode_wide()
            .chain(Some(0))
            .collect();
        let target: Vec<u16> = std::ffi::OsStr::new(&url)
            .encode_wide()
            .chain(Some(0))
            .collect();
        #[link(name = "shell32")]
        unsafe extern "system" {
            fn ShellExecuteW(
                hwnd: *mut std::ffi::c_void,
                operation: *const u16,
                file: *const u16,
                parameters: *const u16,
                directory: *const u16,
                show_command: i32,
            ) -> isize;
        }
        let result = unsafe {
            ShellExecuteW(
                std::ptr::null_mut(),
                verb.as_ptr(),
                target.as_ptr(),
                std::ptr::null(),
                std::ptr::null(),
                1,
            )
        };
        if result <= 32 {
            return Err("Could not open the system browser".to_owned());
        }
        return Ok(());
    }
    #[cfg(not(target_os = "windows"))]
    Err("System browser opening is unsupported on this platform".to_owned())
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    let app = tauri::Builder::default()
        .setup(|app| {
            let app_data_dir = app.path().app_data_dir()?;
            let resource_dir = app.path().resource_dir()?;
            let backend = BackendRuntime::start(&app_data_dir, &resource_dir).map_err(|error| {
                let diagnostic_path = app_data_dir.join("backend-startup-error.txt");
                let _ = fs::write(&diagnostic_path, format!("{error}\n"));
                eprintln!(
                    "Kardo backend startup failed; details saved to {}",
                    diagnostic_path.display()
                );
                io::Error::new(io::ErrorKind::Other, error)
            })?;
            app.manage(backend);
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![
            backend_health,
            omniroute_health,
            omniroute_save_credential,
            omniroute_delete_credential,
            omniroute_management_status,
            omniroute_management_save_credential,
            omniroute_management_delete_credential,
            omniroute_provider_connections,
            omniroute_provider_create,
            omniroute_provider_adopt,
            omniroute_provider_update,
            omniroute_provider_delete,
            omniroute_provider_test,
            omniroute_provider_models,
            omniroute_models,
            omniroute_save_profile,
            omniroute_select_profile,
            omniroute_get_profile,
            local_status,
            local_generate,
            memory_save,
            memory_search,
            memory_set_obsidian_vault,
            memory_export,
            mem0_status,
            mem0_save_credential,
            mem0_delete_credential,
            mem0_search,
            tasks_list,
            task_details,
            task_orchestration,
            task_analyze,
            task_consult_plan,
            task_approve_plan,
            task_execute,
            task_cancel_execution,
            codex_auth_status,
            codex_login_start,
            task_create,
            execution_capabilities,
            execution_select,
            token_usage,
            get_locale,
            set_locale,
            gemini_notebook_status,
            gemini_notebook_configure,
            gemini_notebook_oauth_start,
            gemini_notebook_list,
            gemini_notebook_disable,
            open_google_oauth_url,
            open_codex_login_url,
            github_copilot_oauth_status,
            github_copilot_oauth_configure,
            github_copilot_oauth_start,
            github_copilot_oauth_poll,
            github_copilot_oauth_disconnect,
            github_copilot_sdk_test,
            open_github_copilot_verification_url
        ])
        .build(tauri::generate_context!())
        .expect("Kardo desktop runtime failed");
    app.run(|app_handle, event| {
        if matches!(event, RunEvent::Exit) {
            app_handle.state::<BackendRuntime>().shutdown();
        }
    });
}

fn safe_backend_error_reason(response: &serde_json::Value) -> Option<&str> {
    response
        .get("detail")
        .and_then(serde_json::Value::as_str)
        .filter(|detail| {
            !detail.is_empty()
                && detail.len() <= 80
                && detail
                    .bytes()
                    .all(|byte| byte.is_ascii_lowercase() || byte.is_ascii_digit() || byte == b'_')
        })
}

#[cfg(feature = "gui-lifecycle-probe")]
#[derive(Default, Serialize)]
struct GuiLifecycleProbeReport {
    webview_user_data_dir: Option<PathBuf>,
    lifecycle_trace_path: Option<PathBuf>,
    webview_profile_created: bool,
    webview_document_scripts_ready: bool,
    webview_creation_error: Option<String>,
    setup_completed: bool,
    window_close_requested: bool,
    window_close_call_succeeded: bool,
    run_event_exit: bool,
    watchdog_triggered: bool,
    stdin_shutdown_sent: bool,
    backend_pid: Option<u32>,
    backend_exit_code: Option<i32>,
    backend_pid_absent: Option<bool>,
    passed: bool,
}

#[cfg(feature = "gui-lifecycle-probe")]
fn write_gui_lifecycle_probe_report(path: &Path, report: &GuiLifecycleProbeReport) -> bool {
    serde_json::to_vec_pretty(report)
        .ok()
        .is_some_and(|json| fs::write(path, json).is_ok())
}

#[cfg(feature = "gui-lifecycle-probe")]
fn write_gui_lifecycle_probe_phase(path: &Path, phase: &str, detail: Option<&str>) -> bool {
    let timestamp_ms = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map(|duration| duration.as_millis())
        .unwrap_or_default();
    let record = serde_json::json!({
        "timestamp_unix_ms": timestamp_ms,
        "windows_thread_id": gui_lifecycle_probe_windows_thread_id(),
        "phase": phase,
        "detail": detail,
    });
    let Ok(bytes) = serde_json::to_vec(&record) else {
        return false;
    };
    let Ok(mut file) = fs::OpenOptions::new().create(true).append(true).open(path) else {
        return false;
    };
    file.write_all(&bytes)
        .and_then(|()| file.write_all(b"\n"))
        .and_then(|()| file.flush())
        .is_ok()
}

#[cfg(all(feature = "gui-lifecycle-probe", target_os = "windows"))]
fn gui_lifecycle_probe_windows_thread_id() -> Option<u32> {
    #[link(name = "kernel32")]
    unsafe extern "system" {
        fn GetCurrentThreadId() -> u32;
    }
    Some(unsafe { GetCurrentThreadId() })
}

#[cfg(all(feature = "gui-lifecycle-probe", not(target_os = "windows")))]
fn gui_lifecycle_probe_windows_thread_id() -> Option<u32> {
    None
}

#[cfg(feature = "gui-lifecycle-probe")]
fn gui_lifecycle_probe_pid_absent(pid: u32) -> Option<bool> {
    use std::{ffi::c_void, mem::size_of};

    #[repr(C)]
    struct ProcessEntry32W {
        size: u32,
        usage: u32,
        process_id: u32,
        default_heap_id: usize,
        module_id: u32,
        thread_count: u32,
        parent_process_id: u32,
        base_priority: i32,
        flags: u32,
        exe_file: [u16; 260],
    }

    #[link(name = "kernel32")]
    extern "system" {
        fn CreateToolhelp32Snapshot(flags: u32, process_id: u32) -> *mut c_void;
        fn Process32FirstW(snapshot: *mut c_void, entry: *mut ProcessEntry32W) -> i32;
        fn Process32NextW(snapshot: *mut c_void, entry: *mut ProcessEntry32W) -> i32;
        fn CloseHandle(handle: *mut c_void) -> i32;
        fn GetLastError() -> u32;
    }

    const TH32CS_SNAPPROCESS: u32 = 0x0000_0002;
    const ERROR_NO_MORE_FILES: u32 = 18;
    let snapshot = unsafe { CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0) };
    if snapshot.is_null() || snapshot as isize == -1 {
        return None;
    }

    let mut entry = ProcessEntry32W {
        size: size_of::<ProcessEntry32W>() as u32,
        usage: 0,
        process_id: 0,
        default_heap_id: 0,
        module_id: 0,
        thread_count: 0,
        parent_process_id: 0,
        base_priority: 0,
        flags: 0,
        exe_file: [0; 260],
    };
    let mut result = None;
    let mut has_entry = unsafe { Process32FirstW(snapshot, &mut entry) } != 0;
    if !has_entry && unsafe { GetLastError() } == ERROR_NO_MORE_FILES {
        result = Some(true);
    }
    while has_entry {
        if entry.process_id == pid {
            result = Some(false);
            break;
        }
        has_entry = unsafe { Process32NextW(snapshot, &mut entry) } != 0;
        if !has_entry && unsafe { GetLastError() } == ERROR_NO_MORE_FILES {
            result = Some(true);
        }
    }
    unsafe { CloseHandle(snapshot) };
    result
}

/// Runs a real Tauri/Wry lifecycle probe from the probe executable's OS main thread.
/// This entrypoint is compiled only with the `gui-lifecycle-probe` feature.
#[cfg(feature = "gui-lifecycle-probe")]
pub fn run_gui_lifecycle_probe(data_dir: PathBuf, result_path: PathBuf) -> i32 {
    use std::sync::atomic::{AtomicBool, Ordering};

    let trace_path = result_path.with_extension("trace.jsonl");
    std::env::set_var("KARDO_GUI_LIFECYCLE_TRACE", &trace_path);
    let _ = write_gui_lifecycle_probe_phase(&trace_path, "probe_entry", None);
    let mut context = tauri::generate_context!();
    if !context
        .config()
        .app
        .windows
        .iter()
        .any(|window| window.label == "main")
    {
        let _ = write_gui_lifecycle_probe_phase(&trace_path, "main_window_config_missing", None);
        return 4;
    }

    let backend_pid = Arc::new(Mutex::new(None));
    let backend_exit_observer: Arc<Mutex<Option<Arc<Mutex<Option<i32>>>>>> =
        Arc::new(Mutex::new(None));
    let stdin_shutdown_observer: Arc<Mutex<Option<Arc<AtomicBool>>>> = Arc::new(Mutex::new(None));
    let setup_completed = Arc::new(AtomicBool::new(false));
    let window_close_requested = Arc::new(AtomicBool::new(false));
    let window_close_call_succeeded = Arc::new(AtomicBool::new(false));
    let run_event_exit = Arc::new(AtomicBool::new(false));
    let watchdog_triggered = Arc::new(AtomicBool::new(false));
    let webview_creation_error: Arc<Mutex<Option<String>>> = Arc::new(Mutex::new(None));

    let setup_data_dir = data_dir.clone();
    let webview_user_data_dir = data_dir.join("webview-user-data");
    let setup_webview_profile_path = webview_user_data_dir.join("EBWebView");
    let setup_webview_profile_created = Arc::new(AtomicBool::new(false));
    let setup_webview_profile_created_flag = Arc::clone(&setup_webview_profile_created);
    let setup_backend_pid = Arc::clone(&backend_pid);
    let setup_exit_observer = Arc::clone(&backend_exit_observer);
    let setup_shutdown_observer = Arc::clone(&stdin_shutdown_observer);
    let setup_completed_flag = Arc::clone(&setup_completed);
    let setup_window_close_requested = Arc::clone(&window_close_requested);
    let setup_window_close_succeeded = Arc::clone(&window_close_call_succeeded);
    let setup_watchdog_triggered = Arc::clone(&watchdog_triggered);
    let setup_webview_creation_error = Arc::clone(&webview_creation_error);
    let setup_trace_path = trace_path.clone();

    let (exit_event_tx, exit_event_rx) = mpsc::channel();
    let (watchdog_done_tx, watchdog_done_rx) = mpsc::channel();
    let (close_done_tx, close_done_rx) = mpsc::channel();

    let builder = tauri::Builder::default()
        .setup(move |app| {
            let _ = write_gui_lifecycle_probe_phase(&setup_trace_path, "tauri_setup_started", None);
            let app_handle = app.handle().clone();
            let watchdog_trace_path = setup_trace_path.clone();
            let watchdog_triggered_flag = Arc::clone(&setup_watchdog_triggered);
            thread::spawn(move || {
                if exit_event_rx.recv_timeout(Duration::from_secs(30)).is_err() {
                    watchdog_triggered_flag.store(true, Ordering::SeqCst);
                    let _ = write_gui_lifecycle_probe_phase(
                        &watchdog_trace_path,
                        "watchdog_exit_requested",
                        Some("timeout_seconds=30"),
                    );
                    app_handle.exit(98);
                    let _ = write_gui_lifecycle_probe_phase(
                        &watchdog_trace_path,
                        "watchdog_exit_returned",
                        Some("exit_code=98"),
                    );
                }
                drop(app_handle);
                let _ = watchdog_done_tx.send(());
            });

            let _ = write_gui_lifecycle_probe_phase(
                &setup_trace_path,
                "tauri_created_window_lookup_start",
                Some("window_label=main"),
            );
            let window = match app.get_webview_window("main") {
                Some(window) => {
                    let _ = write_gui_lifecycle_probe_phase(
                        &setup_trace_path,
                        "tauri_created_window_lookup_succeeded",
                        Some("window_label=main"),
                    );
                    window
                }
                None => {
                    let error_message = "Tauri did not create configured main window".to_owned();
                    if let Ok(mut stored_error) = setup_webview_creation_error.lock() {
                        *stored_error = Some(error_message.clone());
                    }
                    let _ = write_gui_lifecycle_probe_phase(
                        &setup_trace_path,
                        "tauri_created_window_lookup_failed",
                        Some(&error_message),
                    );
                    app.handle().exit(94);
                    return Ok(());
                }
            };
            setup_webview_profile_created_flag
                .store(setup_webview_profile_path.is_dir(), Ordering::SeqCst);

            let _ = write_gui_lifecycle_probe_phase(
                &setup_trace_path,
                "backend_runtime_starting",
                None,
            );
            let mut runtime = match BackendRuntime::start(&setup_data_dir, &setup_data_dir) {
                Ok(runtime) => runtime,
                Err(error) => {
                    let _ = write_gui_lifecycle_probe_phase(
                        &setup_trace_path,
                        "backend_runtime_start_failed",
                        Some(&error),
                    );
                    app.handle().exit(92);
                    return Ok(());
                }
            };
            runtime.set_test_phase_log_path(&setup_trace_path);
            let child_id = match runtime.child.lock() {
                Ok(child) => child.id(),
                Err(_) => {
                    let _ = write_gui_lifecycle_probe_phase(
                        &setup_trace_path,
                        "backend_pid_lock_failed",
                        None,
                    );
                    app.handle().exit(93);
                    return Ok(());
                }
            };
            if let Ok(mut pid) = setup_backend_pid.lock() {
                *pid = Some(child_id);
            }
            if let Ok(mut observer) = setup_exit_observer.lock() {
                *observer = Some(Arc::clone(&runtime.test_shutdown_exit_code));
            }
            if let Ok(mut observer) = setup_shutdown_observer.lock() {
                *observer = Some(Arc::clone(&runtime.test_shutdown_command_sent));
            }
            let backend_ready_detail = format!("pid={child_id}");
            let _ = write_gui_lifecycle_probe_phase(
                &setup_trace_path,
                "backend_runtime_ready",
                Some(&backend_ready_detail),
            );
            app.manage(runtime);

            let close_window = Arc::clone(&setup_window_close_requested);
            let close_result = Arc::clone(&setup_window_close_succeeded);
            let close_trace_path = setup_trace_path.clone();
            thread::spawn(move || {
                let navigation_deadline = Instant::now() + Duration::from_secs(10);
                while Instant::now() < navigation_deadline {
                    let navigation_ready =
                        fs::read_to_string(&close_trace_path).is_ok_and(|trace| {
                            trace.contains("\"phase\":\"tauri_created_window_lookup_succeeded\"")
                        });
                    if navigation_ready {
                        break;
                    }
                    thread::sleep(Duration::from_millis(50));
                }
                close_window.store(true, Ordering::SeqCst);
                let _ = write_gui_lifecycle_probe_phase(
                    &close_trace_path,
                    "programmatic_window_close_requested",
                    Some("window_label=main"),
                );
                let close_result_value = window.close();
                let succeeded = close_result_value.is_ok();
                close_result.store(succeeded, Ordering::SeqCst);
                match close_result_value {
                    Ok(()) => {
                        let _ = write_gui_lifecycle_probe_phase(
                            &close_trace_path,
                            "programmatic_window_close_call_succeeded",
                            None,
                        );
                    }
                    Err(error) => {
                        let error_message = error.to_string();
                        let _ = write_gui_lifecycle_probe_phase(
                            &close_trace_path,
                            "programmatic_window_close_call_failed",
                            Some(&error_message),
                        );
                    }
                }
                drop(window);
                let _ = close_done_tx.send(());
            });

            setup_completed_flag.store(true, Ordering::SeqCst);
            let _ =
                write_gui_lifecycle_probe_phase(&setup_trace_path, "tauri_setup_completed", None);
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![backend_health]);

    context.config_mut().app.app_directories_override =
        Some(tauri::utils::config::AppDirectoriesOverride::Directories(
            tauri::utils::config::AppDirectoryOverrides {
                local_data: Some(webview_user_data_dir.clone()),
                ..Default::default()
            },
        ));

    let app = match builder.build(context) {
        Ok(app) => app,
        Err(error) => {
            let error_message = error.to_string();
            let _ = write_gui_lifecycle_probe_phase(
                &trace_path,
                "tauri_builder_failed",
                Some(&error_message),
            );
            let report = GuiLifecycleProbeReport {
                lifecycle_trace_path: Some(trace_path.clone()),
                ..Default::default()
            };
            let _ = write_gui_lifecycle_probe_report(&result_path, &report);
            return 2;
        }
    };

    let _ = write_gui_lifecycle_probe_phase(&trace_path, "app_run_starting", None);
    let exit_seen = Arc::clone(&run_event_exit);
    let run_event_trace_path = trace_path.clone();
    app.run(move |app_handle, event| {
        if matches!(event, RunEvent::Exit) {
            if let Some(backend) = app_handle.try_state::<BackendRuntime>() {
                backend.shutdown();
            }
            exit_seen.store(true, Ordering::SeqCst);
            let _ = write_gui_lifecycle_probe_phase(&run_event_trace_path, "run_event_exit", None);
            let _ = exit_event_tx.send(());

            let watchdog_finished = watchdog_done_rx
                .recv_timeout(Duration::from_secs(3))
                .is_ok();
            let close_worker_finished = close_done_rx.recv_timeout(Duration::from_secs(3)).is_ok();
            let trace_contents = fs::read_to_string(&run_event_trace_path).unwrap_or_default();
            // Tauri's Ready/setup callback runs only after configured windows are built.
            // Wry waits for each AddScript completion and propagates callback errors before
            // returning, so finding the configured window here proves registration passed.
            let webview_document_scripts_ready =
                trace_contents.contains("\"phase\":\"tauri_created_window_lookup_succeeded\"");
            let exit_code_observer = backend_exit_observer
                .lock()
                .ok()
                .and_then(|observer| observer.clone());
            let backend_exit_code =
                exit_code_observer.and_then(|observer| observer.lock().ok().and_then(|code| *code));
            let pid = backend_pid.lock().ok().and_then(|pid| *pid);
            let backend_pid_absent = pid.and_then(gui_lifecycle_probe_pid_absent);
            let shutdown_sent_flag = stdin_shutdown_observer
                .lock()
                .ok()
                .and_then(|observer| observer.clone());
            let sent_shutdown = shutdown_sent_flag
                .map(|flag| flag.load(Ordering::SeqCst))
                .unwrap_or(false);
            let window_closed = window_close_call_succeeded.load(Ordering::SeqCst);
            let exited = run_event_exit.load(Ordering::SeqCst);
            let watchdog = watchdog_triggered.load(Ordering::SeqCst);
            let setup_ok = setup_completed.load(Ordering::SeqCst);
            let webview_profile_created = setup_webview_profile_created.load(Ordering::SeqCst);
            let passed = webview_profile_created
                && setup_ok
                && window_close_requested.load(Ordering::SeqCst)
                && window_closed
                && exited
                && !watchdog
                && watchdog_finished
                && close_worker_finished
                && webview_document_scripts_ready
                && sent_shutdown
                && backend_exit_code == Some(0)
                && backend_pid_absent == Some(true);
            let report = GuiLifecycleProbeReport {
                webview_user_data_dir: Some(webview_user_data_dir.clone()),
                lifecycle_trace_path: Some(run_event_trace_path.clone()),
                webview_profile_created,
                webview_document_scripts_ready,
                webview_creation_error: webview_creation_error
                    .lock()
                    .ok()
                    .and_then(|error| error.clone()),
                setup_completed: setup_ok,
                window_close_requested: window_close_requested.load(Ordering::SeqCst),
                window_close_call_succeeded: window_closed,
                run_event_exit: exited,
                watchdog_triggered: watchdog,
                stdin_shutdown_sent: sent_shutdown,
                backend_pid: pid,
                backend_exit_code,
                backend_pid_absent,
                passed,
            };
            if !write_gui_lifecycle_probe_report(&result_path, &report) {
                eprintln!("GUI lifecycle probe could not write its result report.");
                return;
            }
            println!(
                "{}",
                serde_json::to_string(&report).unwrap_or_else(|_| "{}".to_owned())
            );
        }
    });
    unreachable!("Tao App::run terminates the process after the event loop exits")
}

#[cfg(test)]
mod backend_runtime_integration_tests {
    use super::{safe_backend_error_reason, verify_backend_sha256, BackendRuntime};
    use sha2::Digest;
    use std::fs;
    use std::io::Write;
    use std::path::PathBuf;
    use std::process::Command;
    use std::sync::atomic::{AtomicBool, Ordering};
    use std::sync::mpsc;
    use std::sync::{Arc, Mutex};
    use std::thread;
    use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};
    use tauri::{Manager, RunEvent};
    use ureq::{Agent, Error};

    struct TemporaryDataDir(PathBuf);

    impl TemporaryDataDir {
        fn new() -> Self {
            let nonce = SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .expect("system clock must be after UNIX epoch")
                .as_nanos();
            let path = std::env::temp_dir().join(format!(
                "kardo-backend-runtime-test-{}-{nonce}",
                std::process::id()
            ));
            fs::create_dir_all(&path).expect("temporary test data directory must be created");
            Self(path)
        }
    }

    impl Drop for TemporaryDataDir {
        fn drop(&mut self) {
            let _ = fs::remove_dir_all(&self.0);
        }
    }

    #[test]
    fn backend_error_reason_allows_only_bounded_codes() {
        assert_eq!(
            safe_backend_error_reason(&serde_json::json!({"detail": "codex_cli_not_found"})),
            Some("codex_cli_not_found")
        );
        assert_eq!(
            safe_backend_error_reason(&serde_json::json!({"detail": "token=secret"})),
            None
        );
        assert_eq!(
            safe_backend_error_reason(&serde_json::json!({"detail": "A".repeat(81)})),
            None
        );
    }

    #[test]
    fn packaged_backend_hash_accepts_exact_bytes_and_rejects_tampering() {
        let data_dir = TemporaryDataDir::new();
        let path = data_dir.0.join("kardo-backend.exe");
        fs::write(&path, b"expected packaged backend bytes").unwrap();
        let expected = format!(
            "{:x}",
            sha2::Sha256::digest(b"expected packaged backend bytes")
        );
        assert!(verify_backend_sha256(&path, &expected).is_ok());

        fs::write(&path, b"tampered backend bytes").unwrap();
        let error = verify_backend_sha256(&path, &expected).unwrap_err();
        assert!(error.contains("SHA-256 mismatch"));
    }

    #[test]
    fn backend_lifecycle_record_preserves_exit_and_shutdown_facts() {
        let data_dir = TemporaryDataDir::new();
        let path = data_dir.0.join("backend-lifecycle.jsonl");
        super::write_backend_lifecycle_record(&path, 4321, true, Some(0), false);

        let line = fs::read_to_string(path).unwrap();
        assert_eq!(line.lines().count(), 1);
        let record: serde_json::Value = serde_json::from_str(line.trim()).unwrap();
        assert_eq!(record["pid"], 4321);
        assert_eq!(record["shutdown_stdin_sent"], true);
        assert_eq!(record["forced"], false);
        assert_eq!(record["exit_code"], 0);
        assert!(record.get("token").is_none());
    }

    #[cfg(not(debug_assertions))]
    #[test]
    fn release_embeds_the_current_packaged_backend_hash() {
        let backend = PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../../backend/build/frozen-backend/kardo-backend.exe");
        let expected = env!("KARDO_BACKEND_SHA256");
        verify_backend_sha256(&backend, expected)
            .expect("release desktop must embed the hash of its packaged backend");
        println!("KARDO_BACKEND_SHA256={expected}");
    }

    #[test]
    fn backend_runtime_authenticates_health_and_shuts_down_cleanly() {
        let data_dir = TemporaryDataDir::new();
        let runtime = BackendRuntime::start(&data_dir.0, &data_dir.0)
            .expect("real BackendRuntime should start and emit its readiness message");
        let client = Agent::config_builder()
            .timeout_global(Some(Duration::from_secs(3)))
            .build()
            .new_agent();
        let live_url = format!("http://127.0.0.1:{}/health/live", runtime.port);

        let live = client
            .get(&live_url)
            .call()
            .expect("live health endpoint should respond before request timeout");
        assert_eq!(live.status().as_u16(), 200);

        let auth_url = format!("http://127.0.0.1:{}/api/health", runtime.port);
        let unauthenticated = client.get(&auth_url).call();
        assert!(
            matches!(unauthenticated, Err(Error::StatusCode(401))),
            "health endpoint must reject requests without a bearer token"
        );

        let health = runtime
            .health()
            .expect("BackendRuntime's in-memory per-run bearer token should authenticate");
        assert_eq!(health.status, "ok");
        assert_eq!(health.schema_version, 14);

        {
            let mut stdin = runtime
                .stdin
                .lock()
                .expect("backend stdin lock must be available");
            writeln!(stdin, "shutdown").expect("shutdown command should be sent over stdin");
            stdin.flush().expect("shutdown command should be flushed");
        }

        let deadline = Instant::now() + Duration::from_secs(8);
        let exit_status = loop {
            let result = runtime
                .child
                .lock()
                .expect("backend process lock must be available")
                .try_wait()
                .expect("backend process status should be readable");
            if let Some(status) = result {
                break status;
            }
            assert!(
                Instant::now() < deadline,
                "backend should exit after the supported stdin shutdown request"
            );
            thread::sleep(Duration::from_millis(25));
        };
        assert_eq!(exit_status.code(), Some(0));
    }
}
