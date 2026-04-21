import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { api } from "../api";
import { AccountSummary } from "../components/AccountSummary";
import { MonthlyTrendChart } from "../components/MonthlyTrendChart";
import { SpendByCategoryChart } from "../components/SpendByCategoryChart";
import { TransactionList } from "../components/TransactionList";
import type { SpendProfile, Transaction, UserSummary } from "../types";

export function UserDashboard() {
  const { id = "1" } = useParams();
  const [summary, setSummary] = useState<UserSummary | null>(null);
  const [profile, setProfile] = useState<SpendProfile | null>(null);
  const [transactions, setTransactions] = useState<Transaction[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    let mounted = true;
    const load = async () => {
      try {
        const [summaryRes, profileRes, txRes] = await Promise.all([
          api.userSummary(id),
          api.userSpendProfile(id),
          api.userTransactions(id),
        ]);
        if (!mounted) return;
        setSummary(summaryRes);
        setProfile(profileRes);
        setTransactions(txRes);
        setError("");
      } catch (err) {
        if (mounted) setError(String((err as Error).message));
      }
    };
    load();
    const interval = window.setInterval(load, 5000);
    return () => {
      mounted = false;
      window.clearInterval(interval);
    };
  }, [id]);

  return (
    <div className="space-y-8">
      <div>
        <p className="eyebrow text-[#ff6200]">My Accounts</p>
        <h1 className="page-title">Transaction history</h1>
      </div>
      {error ? <div className="panel text-rose-200">{error}</div> : null}
      <AccountSummary summary={summary} />
      <div className="grid gap-6 xl:grid-cols-2">
        <SpendByCategoryChart profile={profile} />
        <MonthlyTrendChart profile={profile} />
      </div>
      <TransactionList items={transactions} tone={summary?.financial_outlook.tone || "positive"} />
    </div>
  );
}
