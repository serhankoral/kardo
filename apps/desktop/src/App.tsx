import { useCallback, useEffect, useState } from "react";
import { invoke } from "@tauri-apps/api/core";

type BackendHealth = {
  status: string;
  schema_version: number;
};

export default function App() {
  const [backend, setBackend] = useState<BackendHealth | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [checking, setChecking] = useState(true);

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

  const connected = backend?.status === "ok";

  return (
    <main className="shell">
      <aside className="rail" aria-label="Main navigation">
        <div className="brand-mark" aria-hidden="true">K</div>
        <div className="rail-caption">KARDO</div>
        <div className="rail-indicator" aria-hidden="true" />
      </aside>

      <section className="workspace">
        <header className="topbar">
          <div className="breadcrumb"><span>Workspace</span><span className="slash">/</span><strong>Overview</strong></div>
          <div className="local-badge"><span className="local-dot" />Local workspace</div>
        </header>

        <div className="content">
          <div className="eyebrow">SPRINT 01 · SYSTEM READY</div>
          <h1>Good work starts with<br /><span>a clear plan.</span></h1>
          <p className="intro">Your local workspace is ready. Kardo keeps tasks, permissions, and project context together while Codex handles execution.</p>

          <section className="status-card" aria-labelledby="backend-heading">
            <div className="status-icon" aria-hidden="true">⌘</div>
            <div className="status-copy">
              <h2 id="backend-heading">Local backend</h2>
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

          <div className="footer-note"><span className="lock-icon" aria-hidden="true">◈</span> Services listen on this device only.</div>
        </div>
      </section>
    </main>
  );
}
