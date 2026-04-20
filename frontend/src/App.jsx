import { useEffect, useMemo, useState } from "react";
import { api } from "./api";

const tabs = ["monitor", "investigation", "lineage", "chat"];

function money(v) {
  return `$${Number(v || 0).toLocaleString()}`;
}

function severityClass(severity) {
  if (severity === "HIGH") return "sev-high";
  if (severity === "MEDIUM") return "sev-medium";
  return "sev-low";
}

export default function App() {
  const [activeTab, setActiveTab] = useState("monitor");
  const [meta, setMeta] = useState({ bugs: {}, example_prompts: [] });
  const [dashboard, setDashboard] = useState(null);
  const [layers, setLayers] = useState({});
  const [signals, setSignals] = useState([]);
  const [etlHistory, setEtlHistory] = useState([]);
  const [selectedSignalId, setSelectedSignalId] = useState(null);
  const [investigationTrace, setInvestigationTrace] = useState([]);
  const [proposals, setProposals] = useState([]);
  const [lineage, setLineage] = useState({ nodes: [], edges: [], blast_radius: [] });
  const [lineageSource, setLineageSource] = useState("");
  const [chatMessages, setChatMessages] = useState([]);
  const [chatDisplay, setChatDisplay] = useState([]);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");

  const sourceTables = useMemo(() => signals.map((s) => s.table_name), [signals]);

  async function refreshAll() {
    try {
      setError("");
      await api.bootstrap();
      const [m, d, l, s, e, g] = await Promise.all([
        api.meta(),
        api.dashboard(),
        api.layers(),
        api.signals(20),
        api.etlHistory(10),
        api.lineage(""),
      ]);
      setMeta(m);
      setDashboard(d);
      setLayers(l);
      setSignals(s.items || []);
      setEtlHistory(e.items || []);
      setLineage(g);
    } catch (err) {
      setError(String(err.message || err));
    }
  }

  useEffect(() => {
    refreshAll();
  }, []);

  async function runPipeline() {
    setBusy("pipeline");
    try {
      await api.runPipeline();
      await refreshAll();
    } finally {
      setBusy("");
    }
  }

  async function injectBug(bug) {
    setBusy(`bug:${bug}`);
    try {
      await api.injectBug(bug);
      await refreshAll();
    } finally {
      setBusy("");
    }
  }

  async function resetBugs() {
    setBusy("reset");
    try {
      await api.resetBugs();
      await refreshAll();
    } finally {
      setBusy("");
    }
  }

  async function investigate(signalId) {
    setBusy("investigate");
    try {
      const res = await api.runInvestigation(signalId);
      setSelectedSignalId(signalId);
      setInvestigationTrace(res.events || []);
      setProposals(res.proposals || []);
      setActiveTab("investigation");
      await refreshAll();
    } finally {
      setBusy("");
    }
  }

  async function replayLatest() {
    setBusy("replay");
    try {
      const res = await api.latestInvestigation();
      setInvestigationTrace((res.item && res.item.trace) || []);
    } finally {
      setBusy("");
    }
  }

  async function approveProposal(p) {
    setBusy("approve");
    try {
      if (p.kind === "quarantine") {
        await api.approveQuarantine({
          table: p.table,
          filter_sql: p.filter_sql,
          reason: p.reason || "",
        });
      } else if (p.kind === "fix") {
        await api.approveFix(p.sql_statements || []);
      }
      setProposals((prev) => prev.filter((x) => x !== p));
      await refreshAll();
    } finally {
      setBusy("");
    }
  }

  async function refreshLineage(source) {
    setLineageSource(source || "");
    const data = await api.lineage(source || "");
    setLineage(data);
  }

  async function sendChat(text) {
    if (!text.trim()) return;
    const nextDisplay = [...chatDisplay, { role: "user", content: text }];
    const nextMessages = [...chatMessages, { role: "user", content: text }];
    setChatDisplay(nextDisplay);
    setChatMessages(nextMessages);
    setBusy("chat");
    try {
      const res = await api.chat(nextMessages);
      setChatMessages(res.messages || nextMessages);
      setChatDisplay([
        ...nextDisplay,
        { role: "assistant", content: res.final_text || "(no response)", events: res.events || [] },
      ]);
      setError("");
    } catch (err) {
      const msg = String(err.message || err);
      setError(msg);
      setChatDisplay([
        ...nextDisplay,
        {
          role: "assistant",
          content: `Chat failed. ${msg}`,
          events: [],
        },
      ]);
      setChatMessages(nextMessages);
    } finally {
      setBusy("");
    }
  }

  return (
    <div className="page">
      <header className="hero">
        <div>
          <p className="eyebrow">Sentinel Control Tower</p>
          <h1>AI Incident Command for ETL Integrity</h1>
          <p className="sub">Realtime anomaly triage, blast radius mapping, and one-click remediation.</p>
        </div>
        <div className="hero-actions">
          <button onClick={runPipeline} disabled={busy !== ""}>Run ETL</button>
          <button onClick={resetBugs} disabled={busy !== ""} className="ghost">Reset Bugs</button>
        </div>
      </header>

      {error ? <div className="error">{error}</div> : null}

      <section className="kpis">
        <Kpi title="Yesterday Revenue" value={money(dashboard?.kpis?.revenue_yesterday)} />
        <Kpi title="7-Day Revenue" value={money(dashboard?.kpis?.revenue_7d)} />
        <Kpi title="Open Signals" value={dashboard?.kpis?.open_signals ?? 0} />
        <Kpi title="High Severity" value={dashboard?.kpis?.high_signals ?? 0} />
      </section>

      <section className="layout">
        <aside className="side-panel">
          <h3>Bug Injection Lab</h3>
          {Object.entries(meta.bugs || {}).map(([name, desc]) => (
            <button key={name} className="bug-btn" onClick={() => injectBug(name)} disabled={busy !== ""}>
              <span>{name.replaceAll("_", " ")}</span>
              <small>{desc}</small>
            </button>
          ))}
          <div className="meter">
            <div>{money(dashboard?.token_meter?.prevented_usd)} prevented</div>
            <small>
              {money(dashboard?.token_meter?.cost_usd)} spent on {(dashboard?.token_meter?.input_tokens || 0) + (dashboard?.token_meter?.output_tokens || 0)} tokens
            </small>
          </div>
        </aside>

        <main className="content">
          <nav className="tabs">
            {tabs.map((t) => (
              <button
                key={t}
                className={activeTab === t ? "active" : ""}
                onClick={() => setActiveTab(t)}
              >
                {t}
              </button>
            ))}
          </nav>

          {activeTab === "monitor" ? (
            <section>
              <div className="layer-grid">
                {Object.entries(layers || {}).map(([layer, entries]) => (
                  <div key={layer} className="card">
                    <h3>{layer}</h3>
                    {(entries || []).map((t) => (
                      <div key={t.table} className="table-row">
                        <div>{t.table}</div>
                        <div>{t.row_count.toLocaleString()} rows</div>
                        <span className={`dot ${t.health}`}></span>
                      </div>
                    ))}
                  </div>
                ))}
              </div>

              <div className="card">
                <h3>Recent Signals</h3>
                {signals.map((s) => (
                  <div className="signal" key={s.signal_id}>
                    <div className="signal-top">
                      <strong>{s.table_name}</strong>
                      <span className={severityClass(s.severity)}>{s.severity}</span>
                    </div>
                    <p>{s.metric}: {s.details}</p>
                    <button onClick={() => investigate(s.signal_id)} disabled={busy !== ""}>Investigate</button>
                  </div>
                ))}
              </div>
            </section>
          ) : null}

          {activeTab === "investigation" ? (
            <section className="card">
              <div className="split">
                <h3>Investigation Feed</h3>
                <div>
                  <button onClick={replayLatest} disabled={busy !== ""}>Replay Last</button>
                </div>
              </div>
              <div className="trace">
                {(investigationTrace || []).map((ev, idx) => (
                  <pre key={idx}>{JSON.stringify(ev, null, 2)}</pre>
                ))}
              </div>
              {proposals.length ? (
                <>
                  <h4>Proposals</h4>
                  {proposals.map((p, idx) => (
                    <div key={idx} className="proposal">
                      <pre>{JSON.stringify(p, null, 2)}</pre>
                      <button onClick={() => approveProposal(p)} disabled={busy !== ""}>Approve</button>
                    </div>
                  ))}
                </>
              ) : null}
              {selectedSignalId ? <small>Signal #{selectedSignalId}</small> : null}
            </section>
          ) : null}

          {activeTab === "lineage" ? (
            <section className="card">
              <div className="split">
                <h3>Lineage and Blast Radius</h3>
                <select value={lineageSource} onChange={(e) => refreshLineage(e.target.value)}>
                  <option value="">No highlight</option>
                  {sourceTables.map((n) => (
                    <option key={n} value={n}>{n}</option>
                  ))}
                </select>
              </div>
              <div className="lineage-columns">
                {["raw", "staging", "mart", "consumer"].map((layer) => (
                  <div key={layer}>
                    <h4>{layer}</h4>
                    {(lineage.nodes || [])
                      .filter((n) => n.layer === layer)
                      .map((n) => (
                        <div key={n.id} className={`node ${n.highlighted ? "hot" : ""} ${n.is_source ? "source" : ""}`}>
                          {n.id}
                        </div>
                      ))}
                  </div>
                ))}
              </div>
              <h4>Edge Transformations</h4>
              <div className="trace">
                {(lineage.edges || []).map((e, i) => (
                  <div key={i} className={`edge ${e.hot ? "hot" : ""}`}>
                    <strong>{e.source}</strong> → <strong>{e.target}</strong> <small>{e.label}</small>
                  </div>
                ))}
              </div>
            </section>
          ) : null}

          {activeTab === "chat" ? (
            <ChatPanel prompts={meta.example_prompts || []} onSend={sendChat} messages={chatDisplay} busy={busy !== ""} />
          ) : null}
        </main>
      </section>

      <section className="card">
        <h3>ETL Run History</h3>
        <div className="history-grid">
          {etlHistory.map((r) => (
            <div key={`${r.run_id}-${r.stage}`} className="history-item">
              <strong>Run #{r.run_id}</strong>
              <div>{r.stage}</div>
              <div>{r.rows_in} → {r.rows_out}</div>
              <div>{r.status}</div>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}

function Kpi({ title, value }) {
  return (
    <div className="kpi">
      <small>{title}</small>
      <strong>{value}</strong>
    </div>
  );
}

function ChatPanel({ prompts, onSend, messages, busy }) {
  const [text, setText] = useState("");
  return (
    <section className="card">
      <h3>Chat with Sentinel</h3>
      <div className="chips">
        {prompts.map((p) => (
          <button key={p} onClick={() => onSend(p)} disabled={busy}>{p}</button>
        ))}
      </div>
      <div className="chat-log">
        {messages.map((m, i) => (
          <div key={i} className={`chat-msg ${m.role}`}>
            <strong>{m.role}</strong>
            <p>{m.content}</p>
          </div>
        ))}
      </div>
      <div className="chat-box">
        <input value={text} onChange={(e) => setText(e.target.value)} placeholder="Ask Sentinel about your pipeline..." />
        <button
          onClick={() => {
            onSend(text);
            setText("");
          }}
          disabled={busy}
        >
          Send
        </button>
      </div>
    </section>
  );
}
