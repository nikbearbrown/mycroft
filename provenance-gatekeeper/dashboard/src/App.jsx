import { useEffect, useState } from "react";
import { loginAdmin, fetchDashboardSummary } from "./services/api";
import "./App.css";

export default function App() {
  const [token, setToken] = useState(() => sessionStorage.getItem("gk_jwt") || "");
  const [username, setUsername] = useState("admin");
  const [password, setPassword] = useState("");
  const [authError, setAuthError] = useState("");

  const [data, setData] = useState(null);
  const [filter, setFilter] = useState("ALL");
  const [loading, setLoading] = useState(false);

  const loadTelemetry = async (jwt) => {
    setLoading(true);
    try {
      const summary = await fetchDashboardSummary(jwt);
      setData(summary);
      setAuthError("");
    } catch (err) {
      if (err.message === "UNAUTHORIZED") {
        sessionStorage.removeItem("gk_jwt");
        setToken("");
        setAuthError("Session expired. Please sign in again.");
      } else {
        setAuthError(err.message);
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (token) {
      loadTelemetry(token);
    }
  }, [token]);

  const handleLogin = async (e) => {
    e.preventDefault();
    setAuthError("");
    try {
      const jwt = await loginAdmin(username, password);
      sessionStorage.setItem("gk_jwt", jwt);
      setToken(jwt);
    } catch (err) {
      setAuthError(err.message);
    }
  };

  const handleLogout = () => {
    sessionStorage.removeItem("gk_jwt");
    setToken("");
    setData(null);
  };

  if (!token) {
    return (
      <div className="portal" style={{ maxWidth: "420px", marginTop: "6rem" }}>
        <div className="panel">
          <h1>Provenance Gatekeeper</h1>
          <p className="subtitle" style={{ marginBottom: "1.25rem" }}>
            Authenticate with JWT to access live telemetry
          </p>
          <form onSubmit={handleLogin} style={{ display: "grid", gap: "0.85rem" }}>
            <input
              type="text"
              placeholder="Username"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              required
              style={{ padding: "0.65rem", borderRadius: "6px", border: "1px solid var(--border)", background: "#0f1523", color: "var(--text)" }}
            />
            <input
              type="password"
              placeholder="Password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              style={{ padding: "0.65rem", borderRadius: "6px", border: "1px solid var(--border)", background: "#0f1523", color: "var(--text)" }}
            />
            {authError && <small style={{ color: "var(--red)" }}>{authError}</small>}
            <button type="submit" className="filter-btn active" style={{ padding: "0.65rem" }}>
              Sign In
            </button>
          </form>
        </div>
      </div>
    );
  }

  const metrics = data?.metrics || { totalEvaluated: 0, hallucinationsBlocked: 0, cacheHitRate: 0, avgLatencyMs: 0 };
  const services = data?.services || [];
  const payloads = data?.blockedPayloads || [];

  const varianceTypes = ["ALL", "Magnitude Error", "Polarity Error", "Unverified Entity"];
  const filteredPayloads =
    filter === "ALL" ? payloads : payloads.filter((item) => item.varianceType === filter);

  return (
    <div className="portal">
      <header className="portal-header">
        <div>
          <h1>Provenance Gatekeeper</h1>
          <p className="subtitle">Live JWT-Authenticated Telemetry & Hallucination Ledger</p>
        </div>
        <div style={{ display: "flex", gap: "0.75rem", alignItems: "center" }}>
          <button className="filter-btn" onClick={() => loadTelemetry(token)} disabled={loading}>
            {loading ? "Syncing..." : "Refresh"}
          </button>
          <button className="filter-btn" onClick={handleLogout}>
            Sign Out
          </button>
          <span className="status-pill">● LIVE API</span>
        </div>
      </header>

      {authError && (
        <div className="panel" style={{ borderColor: "var(--red)", color: "var(--red)" }}>
          {authError}
        </div>
      )}

      <section className="kpi-grid">
        <div className="card">
          <span className="card-label">Claims Evaluated</span>
          <strong className="card-value">{metrics.totalEvaluated.toLocaleString()}</strong>
        </div>
        <div className="card card-alert">
          <span className="card-label">Hallucinations Blocked</span>
          <strong className="card-value">{metrics.hallucinationsBlocked}</strong>
        </div>
        <div className="card card-accent">
          <span className="card-label">Redis Cache Hit Rate</span>
          <strong className="card-value">{metrics.cacheHitRate}%</strong>
        </div>
        <div className="card">
          <span className="card-label">Avg Intercept Latency</span>
          <strong className="card-value">{metrics.avgLatencyMs} ms</strong>
        </div>
      </section>

      <section className="panel">
        <h2>Microservice Infrastructure Health</h2>
        <div className="service-grid">
          {services.map((svc) => (
            <div key={svc.name} className="service-item">
              <div className="service-top">
                <strong>{svc.name}</strong>
                <span className={svc.status === "healthy" ? "badge-ok" : "badge-fail"}>
                  {svc.status.toUpperCase()}
                </span>
              </div>
              <small>Port: {svc.port} · {svc.detail}</small>
            </div>
          ))}
        </div>
      </section>

      <section className="panel">
        <div className="panel-header">
          <h2>Intercepted Hallucination Ledger</h2>
          <div className="filter-bar">
            {varianceTypes.map((type) => (
              <button
                key={type}
                className={filter === type ? "filter-btn active" : "filter-btn"}
                onClick={() => setFilter(type)}
              >
                {type}
              </button>
            ))}
          </div>
        </div>

        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Claim ID</th>
                <th>Timestamp</th>
                <th>Generated AI Claim</th>
                <th>ChromaDB Ground Truth</th>
                <th>Variance Type</th>
                <th>Cache</th>
                <th>n8n Alert</th>
              </tr>
            </thead>
            <tbody>
              {filteredPayloads.map((row) => (
                <tr key={row.id}>
                  <td className="mono">{row.id}</td>
                  <td className="mono muted">{row.timestamp}</td>
                  <td>{row.claim}</td>
                  <td className="truth">{row.groundTruth}</td>
                  <td><span className="badge-fail">{row.varianceType}</span></td>
                  <td><span className={row.cacheStatus === "HIT" ? "badge-hit" : "badge-miss"}>{row.cacheStatus}</span></td>
                  <td>{row.alertSent ? "Dispatched" : "Pending"}</td>
                </tr>
              ))}
              {filteredPayloads.length === 0 && (
                <tr>
                  <td colSpan="7" className="muted">No intercepted payloads match this filter yet.</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}