import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";
import type { SpendProfile } from "../types";

const COLORS = ["#ff6200", "#4e4b9b", "#9b9b9b", "#f59e0b", "#ef4444", "#38bdf8"];

export function SpendByCategoryChart({ profile }: { profile: SpendProfile | null }) {
  return (
    <div className="panel h-[340px]">
      <h3 className="section-title">Spend By Category</h3>
      <ResponsiveContainer width="100%" height="100%">
        <PieChart>
          <Pie data={profile?.categories || []} dataKey="total_usd" nameKey="category" innerRadius={70} outerRadius={110}>
            {(profile?.categories || []).map((entry, index) => (
              <Cell key={entry.category} fill={COLORS[index % COLORS.length]} />
            ))}
          </Pie>
          <Tooltip />
        </PieChart>
      </ResponsiveContainer>
    </div>
  );
}
