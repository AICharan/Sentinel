import type { FixOption } from "../types";

export function DiffViewer({ fix, onClose }: { fix: FixOption | null; onClose: () => void }) {
  if (!fix) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/85 p-6">
      <div className="max-h-[90vh] w-full max-w-6xl overflow-auto rounded-[32px] border border-white/10 bg-slate-900 p-6 shadow-panel">
        <div className="mb-6 flex items-center justify-between">
          <div>
            <h3 className="text-2xl font-semibold text-white">{fix.title}</h3>
            <p className="text-sm text-slate-400">{fix.strategy} strategy</p>
          </div>
          <button className="button-secondary" onClick={onClose}>Close</button>
        </div>
        <div className="space-y-6">
          {fix.file_edits.map((edit) => (
            <div key={edit.path} className="grid gap-4 xl:grid-cols-2">
              <div className="rounded-2xl bg-slate-950/70 p-4">
                <p className="mb-2 text-sm font-semibold text-rose-300">Before: {edit.path}</p>
                <pre className="whitespace-pre-wrap text-xs text-slate-200">{edit.before}</pre>
              </div>
              <div className="rounded-2xl bg-slate-950/70 p-4">
                <p className="mb-2 text-sm font-semibold text-emerald-300">After: {edit.path}</p>
                <pre className="whitespace-pre-wrap text-xs text-slate-200">{edit.after}</pre>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
