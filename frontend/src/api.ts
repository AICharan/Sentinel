import type { ChangePayload, FixOption, Impact, Snapshot, SpendProfile, TestResult, Transaction, TraceEvent, UserSummary } from "./types";

const API_BASE = import.meta.env.VITE_API_BASE || "http://127.0.0.1:8000/api";

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!response.ok) {
    throw new Error(await response.text());
  }
  return response.json() as Promise<T>;
}

export const api = {
  health: () => request<{ ok: boolean }>("/health"),
  users: () => request<{ user_id: string; name: string; email: string; home_currency: string }[]>("/users"),
  userSummary: (id: string) => request<UserSummary>(`/users/${id}/summary`),
  userTransactions: (id: string) => request<Transaction[]>(`/users/${id}/transactions`),
  userSpendProfile: (id: string) => request<SpendProfile>(`/users/${id}/spend-profile`),
  graph: () => request<{ nodes: any[]; edges: any[] }>("/admin/graph"),
  pipelineStatus: () => request<any>("/admin/pipeline-status"),
  injectChange: (change: ChangePayload) => request<{ change: ChangePayload; analysis: Impact; trace: TraceEvent[] }>("/admin/inject-change", { method: "POST", body: JSON.stringify({ change }) }),
  snapshots: () => request<Snapshot[]>("/admin/snapshots"),
  latestAgentRun: () => request<any>("/admin/agent-runs/latest"),
  parseChange: (description: string) => request<ChangePayload>("/ai/parse-nl-change", { method: "POST", body: JSON.stringify({ description }) }),
  analyze: (change: ChangePayload) => request<Impact>("/ai/analyze", { method: "POST", body: JSON.stringify({ change }) }),
  generateFixes: (change: ChangePayload, impact: Impact) => request<{ fixes: FixOption[]; trace: TraceEvent[] }>("/ai/generate-fixes", { method: "POST", body: JSON.stringify({ change, impact }) }),
  runPipeline: () => request<any>("/pipeline/run", { method: "POST" }),
  runTests: () => request<{ result: TestResult; trace: TraceEvent[] }>("/pipeline/test", { method: "POST" }),
  applyFix: (change: ChangePayload, fix: FixOption) => request<any>("/pipeline/apply-fix", { method: "POST", body: JSON.stringify({ change, fix }) }),
  rollback: (snapshotId: string) => request<any>("/pipeline/rollback", { method: "POST", body: JSON.stringify({ snapshot_id: snapshotId }) }),
};
