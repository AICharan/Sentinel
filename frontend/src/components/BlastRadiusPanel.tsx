import type { Impact } from "../types";

export function BlastRadiusPanel({ impact }: { impact: Impact | null }) {
  return (
    <div className="panel">
      <h3 className="section-title">Blast Radius</h3>
      {!impact ? <p className="mt-4 text-sm text-slate-500">No active incident yet.</p> : (
        <div className="mt-4 space-y-4 text-sm text-slate-700">
          <div className="grid gap-4 md:grid-cols-2">
            <div className="rounded-2xl border border-slate-200 bg-[#fafafa] p-4">
              <p className="label">Severity</p>
              <p className="value capitalize text-slate-800">{impact.severity}</p>
            </div>
            <div className="rounded-2xl border border-slate-200 bg-[#fafafa] p-4">
              <p className="label">Confidence</p>
              <p className="value text-slate-800">{Math.round(impact.confidence * 100)}%</p>
            </div>
          </div>
          <p>{impact.plain_english}</p>
          <p>Estimated rows impacted: {impact.estimated_rows_impacted.toLocaleString()}</p>
          <p>Affected nodes: {impact.affected_nodes.join(", ") || "None"}</p>
          <p>Affected files: {impact.affected_files.join(", ") || "None"}</p>
          <p>Affected dashboards: {impact.affected_consumer_views.join(", ") || "None"}</p>
        </div>
      )}
    </div>
  );
}
