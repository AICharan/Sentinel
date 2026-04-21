import type { TraceEvent } from "../types";

export function CodexTracePanel({ trace }: { trace: TraceEvent[] }) {
  return (
    <div className="panel">
      <h3 className="section-title">Codex Trace</h3>
      <div className="mt-4 space-y-3">
        {trace.length === 0 ? <p className="text-sm text-slate-500">Trace is ready. Start with a change parse or demo scenario.</p> : null}
        {trace.map((item) => (
          <div key={`${item.step}-${item.timestamp}`} className="rounded-2xl border border-slate-200 bg-[#fafafa] p-4">
            <div className="flex items-center justify-between gap-3">
              <strong className="text-slate-800">{item.title}</strong>
              <span className={`badge ${item.status === "failed" ? "badge-red" : "badge-green"}`}>{item.status}</span>
            </div>
            <p className="mt-2 text-sm text-slate-600">{item.detail}</p>
            <p className="mt-1 text-xs text-slate-500">{item.timestamp}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
