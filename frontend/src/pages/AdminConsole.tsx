import { useEffect, useState } from "react";
import { api } from "../api";
import { BlastRadiusPanel } from "../components/BlastRadiusPanel";
import { ChangeInjector } from "../components/ChangeInjector";
import { CodexTracePanel } from "../components/CodexTracePanel";
import { DependencyGraph } from "../components/DependencyGraph";
import { DiffViewer } from "../components/DiffViewer";
import { FixOptionsCards } from "../components/FixOptionsCards";
import { SnapshotHistory } from "../components/SnapshotHistory";
import { TestResultsPanel } from "../components/TestResultsPanel";
import type { ChangePayload, FixOption, GraphEdge, GraphNode, Impact, Snapshot, TestResult, TraceEvent } from "../types";

const scenarios = [
  { label: "Column rename", description: "I renamed amount to amt in raw_transactions" },
  { label: "Taxonomy change", description: "Taxonomy change: category Food splits into Groceries and Restaurants" },
  { label: "Type change", description: "Type change: txn_date from TEXT to TIMESTAMP" },
  { label: "FX column rename", description: "FX column rename: fx_rates.rate_to_usd -> usd_rate" },
  { label: "New required column", description: "New required column: raw_transactions gains txn_channel with NOT NULL" },
];

export function AdminConsole() {
  const [graphNodes, setGraphNodes] = useState<GraphNode[]>([]);
  const [graphEdges, setGraphEdges] = useState<GraphEdge[]>([]);
  const [change, setChange] = useState<ChangePayload | null>(null);
  const [impact, setImpact] = useState<Impact | null>(null);
  const [fixes, setFixes] = useState<FixOption[]>([]);
  const [trace, setTrace] = useState<TraceEvent[]>([]);
  const [snapshots, setSnapshots] = useState<Snapshot[]>([]);
  const [tests, setTests] = useState<TestResult | null>(null);
  const [status, setStatus] = useState<any>(null);
  const [error, setError] = useState("");
  const [diffFix, setDiffFix] = useState<FixOption | null>(null);

  const hasActiveIncident = !!change;

  const refresh = async () => {
    try {
      const [graph, snapRes, statusRes] = await Promise.all([api.graph(), api.snapshots(), api.pipelineStatus()]);
      setGraphNodes(graph.nodes);
      setGraphEdges(graph.edges);
      setSnapshots(snapRes);
      setStatus(statusRes);
    } catch (err) {
      setError(String((err as Error).message));
    }
  };

  useEffect(() => {
    refresh();
  }, []);

  useEffect(() => {
    if (!hasActiveIncident) return;
    const interval = window.setInterval(refresh, 2000);
    return () => window.clearInterval(interval);
  }, [hasActiveIncident]);

  const parseScenario = async (description: string) => {
    try {
      const parsed = await api.parseChange(description);
      setChange(parsed);
      setTrace(parsed.trace || []);
      setError("");
    } catch (err) {
      setError(String((err as Error).message));
    }
  };

  const injectChange = async (payload: ChangePayload) => {
    try {
      const response = await api.injectChange(payload);
      setChange(response.change);
      setImpact(response.analysis);
      setTrace(response.trace);
      setFixes([]);
      await refresh();
    } catch (err) {
      setError(String((err as Error).message));
    }
  };

  const generateFixes = async () => {
    if (!change || !impact) return;
    try {
      const response = await api.generateFixes(change, impact);
      setFixes(response.fixes);
      setTrace((prev) => [...prev, ...response.trace]);
    } catch (err) {
      setError(String((err as Error).message));
    }
  };

  const applyFix = async (fix: FixOption) => {
    if (!change) return;
    try {
      const response = await api.applyFix(change, fix);
      setTrace((prev) => [...prev, ...response.trace]);
      setTests(response.tests);
      await refresh();
    } catch (err) {
      setError(String((err as Error).message));
    }
  };

  const rollback = async (snapshotId: string) => {
    try {
      const response = await api.rollback(snapshotId);
      setTrace((prev) => [...prev, ...response.trace]);
      setTests(response.tests);
      await refresh();
    } catch (err) {
      setError(String((err as Error).message));
    }
  };

  const runPipeline = async () => {
    const response = await api.runPipeline();
    setTrace((prev) => [...prev, ...(response.trace || [])]);
    await refresh();
  };

  const runTests = async () => {
    const response = await api.runTests();
    setTests(response.result);
    setTrace((prev) => [...prev, ...response.trace]);
  };

  const healthTone = status?.healthy ? "badge-green" : "badge-red";

  return (
    <div className="space-y-8">
      <div className="hero">
        <div>
          <p className="eyebrow text-[#ff6200]">Operations Console</p>
          <h1 className="page-title">Codex-integrated ETL impact analysis and auto-remediation</h1>
          <p className="subtitle text-slate-600">A banking operations surface with visible Codex workflow, real diffs, tests, snapshots, and rollback.</p>
        </div>
        <div className="flex flex-wrap gap-3">
          <span className={`badge ${healthTone}`}>{status?.healthy ? "Pipeline Healthy" : "Needs Remediation"}</span>
          <span className="badge badge-dark">Last run: {status?.last_run_at || "Not yet run"}</span>
          <button className="banking-button" onClick={runPipeline}>Run Pipeline</button>
          <button className="button-secondary" onClick={runTests}>Run Tests</button>
        </div>
      </div>
      {error ? <div className="panel text-rose-700">{error}</div> : null}
      <div className="grid gap-6 xl:grid-cols-[1.2fr_0.8fr]">
        <ChangeInjector scenarios={scenarios} parsedChange={change} onParse={parseScenario} onInject={injectChange} />
        <div className="panel">
          <h3 className="section-title">Pipeline Status</h3>
          <div className="mt-4 space-y-3 text-sm text-slate-300">
            <p>Status: {status?.message || "Loading..."}</p>
            <p>Last run: {status?.last_run_at || "Not yet run"}</p>
            <p>Active change: {change ? `${change.change_type} on ${change.table}` : "None"}</p>
            {change ? <pre className="rounded-2xl bg-white/5 p-3 text-xs text-slate-200">{JSON.stringify(change, null, 2)}</pre> : null}
            <button className="button-secondary" onClick={generateFixes} disabled={!impact}>Generate Fixes</button>
          </div>
        </div>
      </div>
      <div className="grid gap-6 xl:grid-cols-[1.2fr_0.8fr]">
        <DependencyGraph nodes={graphNodes} edges={graphEdges} />
        <CodexTracePanel trace={trace} />
      </div>
      <div className="grid gap-6 xl:grid-cols-[0.9fr_1.1fr]">
        <BlastRadiusPanel impact={impact} />
        <FixOptionsCards fixes={fixes} onViewDiff={setDiffFix} onApply={applyFix} />
      </div>
      <div className="grid gap-6 xl:grid-cols-2">
        <TestResultsPanel result={tests} />
        <SnapshotHistory snapshots={snapshots} onRollback={rollback} />
      </div>
      <DiffViewer fix={diffFix} onClose={() => setDiffFix(null)} />
    </div>
  );
}
