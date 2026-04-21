import type { Snapshot } from "../types";

export function SnapshotHistory({ snapshots, onRollback }: { snapshots: Snapshot[]; onRollback: (id: string) => void }) {
  return (
    <div className="panel">
      <h3 className="section-title">Snapshot History</h3>
      <div className="mt-4 space-y-3">
        {snapshots.length === 0 ? <p className="text-sm text-slate-500">No snapshots yet.</p> : null}
        {snapshots.map((snapshot) => (
          <div key={snapshot.id} className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-[#fafafa] p-4">
            <div>
              <p className="text-sm font-semibold text-slate-800">{snapshot.id}</p>
              <p className="text-xs text-slate-400">{snapshot.timestamp}</p>
            </div>
            <div className="flex items-center gap-3">
              <span className="badge badge-dark">{snapshot.status}</span>
              <button className="button-secondary" onClick={() => onRollback(snapshot.id)}>Rollback</button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
