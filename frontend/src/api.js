const API_BASE = import.meta.env.VITE_API_BASE || "http://127.0.0.1:8000/api";

async function request(path, options = {}) {
  let response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      headers: { "Content-Type": "application/json" },
      ...options,
    });
  } catch (err) {
    throw new Error(
      `Cannot reach backend at ${API_BASE}. Start FastAPI and retry. Original error: ${err.message || err}`
    );
  }
  if (!response.ok) {
    const text = await response.text();
    throw new Error(text || `Request failed: ${response.status}`);
  }
  return response.json();
}

export const api = {
  bootstrap: () => request("/bootstrap", { method: "POST" }),
  dashboard: () => request("/dashboard"),
  layers: () => request("/layers"),
  signals: (limit = 20) => request(`/signals?limit=${limit}`),
  etlHistory: (limit = 10) => request(`/etl-history?limit=${limit}`),
  meta: () => request("/meta"),
  runPipeline: () => request("/pipeline/run", { method: "POST" }),
  injectBug: (bugName) => request(`/bugs/inject/${bugName}`, { method: "POST" }),
  resetBugs: () => request("/bugs/reset", { method: "POST" }),
  runInvestigation: (signalId) =>
    request("/investigations/run", {
      method: "POST",
      body: JSON.stringify({ signal_id: signalId }),
    }),
  latestInvestigation: () => request("/investigations/latest"),
  approveQuarantine: (payload) =>
    request("/proposals/quarantine", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  approveFix: (sqlStatements) =>
    request("/proposals/fix", {
      method: "POST",
      body: JSON.stringify({ sql_statements: sqlStatements }),
    }),
  lineage: (source) => request(`/lineage${source ? `?source=${encodeURIComponent(source)}` : ""}`),
  chat: (messages) =>
    request("/chat", {
      method: "POST",
      body: JSON.stringify({ messages }),
    }),
};
