import type { FixOption } from "../types";

function tone(confidence: number) {
  if (confidence >= 0.85) return "badge-green";
  if (confidence >= 0.65) return "badge-amber";
  return "badge-red";
}

export function FixOptionsCards({
  fixes,
  onViewDiff,
  onApply,
}: {
  fixes: FixOption[];
  onViewDiff: (fix: FixOption) => void;
  onApply: (fix: FixOption) => void;
}) {
  return (
    <div className="panel">
      <div className="mb-4">
        <h3 className="section-title">Fix Options</h3>
        <p className="text-sm text-slate-500">Three deterministic strategies with confidence and exact file edits.</p>
      </div>
      <div className="grid gap-4 xl:grid-cols-3">
        {fixes.length === 0 ? <div className="rounded-3xl border border-dashed border-slate-300 bg-[#fafafa] p-5 text-sm text-slate-500">Generate fixes to compare propagate, alias, and enforce strategies.</div> : null}
        {fixes.map((fix) => (
          <div key={fix.id} className="rounded-3xl border border-slate-200 bg-[#fafafa] p-5">
            <div className="flex items-center justify-between gap-3">
              <h4 className="text-lg font-semibold text-slate-800">{fix.title}</h4>
              <span className={`badge ${tone(fix.confidence)}`}>{Math.round(fix.confidence * 100)}%</span>
            </div>
            <p className="mt-3 text-sm text-slate-600">{fix.description}</p>
            <div className="mt-4 flex flex-wrap gap-2 text-xs text-slate-600">
              <span className="badge badge-blue">{fix.strategy}</span>
              <span className="badge badge-dark">Risk: {fix.estimated_risk}</span>
            </div>
            <div className="mt-5 flex gap-3">
              <button className="button-secondary" onClick={() => onViewDiff(fix)}>View Diff</button>
              <button className="banking-button" onClick={() => onApply(fix)}>Apply</button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
