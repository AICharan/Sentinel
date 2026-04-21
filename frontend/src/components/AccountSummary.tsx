import type { UserSummary } from "../types";

export function AccountSummary({ summary }: { summary: UserSummary | null }) {
  if (!summary) {
    return <div className="panel">Loading account summary...</div>;
  }
  const toneClass = summary.financial_outlook.tone === "negative" ? "badge-red" : "badge-green";
  return (
    <div className="grid gap-4 xl:grid-cols-4">
      <div className="panel">
        <p className="label">Customer</p>
        <h2 className="text-2xl font-semibold text-slate-800">{summary.user.name}</h2>
        <p className="text-slate-500">{summary.user.home_currency} home currency</p>
        <div className="mt-3 flex items-center gap-3">
          <span className={`badge ${toneClass}`}>{summary.financial_outlook.label}</span>
        </div>
      </div>
      <div className="panel">
        <p className="label">Current Month Spend</p>
        <p className="value text-slate-800">${summary.current_month.total_spend_usd.toLocaleString()}</p>
        <p className="text-slate-500">{summary.current_month.month}</p>
      </div>
      <div className="panel">
        <p className="label">Top Category</p>
        <p className="value text-slate-800">{summary.top_category.category}</p>
        <p className="text-slate-500">${summary.top_category.total_usd.toLocaleString()}</p>
      </div>
      <div className="panel">
        <p className="label">Financial Story</p>
        <p className="text-base font-semibold text-slate-800">{summary.financial_outlook.headline}</p>
        <p className="mt-2 text-slate-500">Positive signals: ${summary.posture_metrics.positive_total.toLocaleString()}</p>
        <p className="text-slate-500">Risk signals: ${summary.posture_metrics.risk_total.toLocaleString()}</p>
      </div>
    </div>
  );
}
