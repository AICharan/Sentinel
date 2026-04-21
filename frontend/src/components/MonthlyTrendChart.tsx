import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { SpendProfile } from "../types";

export function MonthlyTrendChart({ profile }: { profile: SpendProfile | null }) {
  return (
    <div className="panel h-[340px]">
      <h3 className="section-title">Monthly Spend Trend</h3>
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={profile?.monthly || []}>
          <defs>
            <linearGradient id="trend" x1="0" x2="0" y1="0" y2="1">
              <stop offset="0%" stopColor="#4e4b9b" stopOpacity={0.5} />
              <stop offset="100%" stopColor="#4e4b9b" stopOpacity={0.05} />
            </linearGradient>
          </defs>
          <CartesianGrid stroke="rgba(148,163,184,0.25)" vertical={false} />
          <XAxis dataKey="month" stroke="#64748b" />
          <YAxis stroke="#64748b" />
          <Tooltip />
          <Area type="monotone" dataKey="total_spend_usd" stroke="#4e4b9b" fill="url(#trend)" />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
