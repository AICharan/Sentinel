import { useEffect, useState } from "react";
import type { ChangePayload } from "../types";

const defaults: ChangePayload = {
  change_type: "column_rename",
  table: "raw_transactions",
  old_name: "amount",
  new_name: "amt",
};

export function ChangeInjector({
  scenarios,
  parsedChange,
  onParse,
  onInject,
}: {
  scenarios: { label: string; description: string }[];
  parsedChange: ChangePayload | null;
  onParse: (description: string) => void;
  onInject: (change: ChangePayload) => void;
}) {
  const [description, setDescription] = useState("I renamed amount to amt in raw_transactions");
  const [change, setChange] = useState<ChangePayload>(defaults);
  useEffect(() => {
    if (parsedChange) {
      setChange(parsedChange);
    }
  }, [parsedChange]);
  return (
    <div className="panel">
      <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
        <div>
          <h3 className="section-title">Inject Change</h3>
          <p className="text-sm text-slate-500">Use natural language or a structured schema event.</p>
        </div>
        <select className="input max-w-sm" onChange={(e) => setDescription(e.target.value)} defaultValue={description}>
          {scenarios.map((scenario) => (
            <option key={scenario.label} value={scenario.description}>{scenario.label}</option>
          ))}
        </select>
      </div>
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="space-y-3">
          <p className="label">Natural Language</p>
          <textarea className="input h-32 w-full" value={description} onChange={(e) => setDescription(e.target.value)} />
          <div className="flex flex-wrap gap-3">
            <button className="banking-button" onClick={() => onParse(description)}>Parse With AI</button>
            <button className="button-secondary" onClick={() => parsedChange && onInject(parsedChange)} disabled={!parsedChange}>Apply Parsed Change</button>
          </div>
        </div>
        <div className="space-y-3">
          <p className="label">Structured Change</p>
          <div className="grid gap-3 md:grid-cols-2">
            <input className="input" value={change.change_type} onChange={(e) => setChange({ ...change, change_type: e.target.value })} />
            <input className="input" value={change.table} onChange={(e) => setChange({ ...change, table: e.target.value })} />
            <input className="input" value={change.old_name || ""} onChange={(e) => setChange({ ...change, old_name: e.target.value })} placeholder="Old name" />
            <input className="input" value={change.new_name || ""} onChange={(e) => setChange({ ...change, new_name: e.target.value })} placeholder="New name" />
          </div>
          <button className="button-secondary" onClick={() => onInject(change)}>Apply To Source</button>
        </div>
      </div>
    </div>
  );
}
