import type { TestResult } from "../types";

export function TestResultsPanel({ result }: { result: TestResult | null }) {
  return (
    <div className="panel">
      <h3 className="section-title">Test Results</h3>
      {!result ? <p className="mt-4 text-sm text-slate-500">No test run yet.</p> : (
        <div className="mt-4 space-y-3">
          <div className="flex items-center gap-3">
            <span className={`badge ${result.ok ? "badge-green" : "badge-red"}`}>{result.ok ? "PASS" : "FAIL"}</span>
            <span className="text-slate-700">{result.summary}</span>
          </div>
          <div className="rounded-2xl border border-slate-200 bg-[#fafafa] p-4">
            <p className="mb-2 text-sm text-slate-500">Individual output</p>
            <pre className="whitespace-pre-wrap text-xs text-slate-700">{result.tests.join("\n") || result.details}</pre>
          </div>
          {!result.ok ? <p className="text-xs text-slate-500">Rollback to a pre-fix snapshot may keep tests failing if the source schema is still broken. That is expected for this demo flow.</p> : null}
        </div>
      )}
    </div>
  );
}
