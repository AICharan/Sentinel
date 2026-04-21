import { useState } from "react";
import type { Transaction } from "../types";

function toBalance(seed: number, transactions: Transaction[], txnId: string) {
  const ordered = [...transactions].sort((a, b) => a.txn_date.localeCompare(b.txn_date) || a.txn_id.localeCompare(b.txn_id));
  let balance = seed;
  for (const item of ordered) {
    balance -= item.amount_usd;
    if (item.txn_id === txnId) {
      return balance;
    }
  }
  return balance;
}

export function TransactionList({ items, tone }: { items: Transaction[]; tone: string }) {
  const [query, setQuery] = useState("");
  const filtered = items.filter((item) => `${item.merchant} ${item.category}`.toLowerCase().includes(query.toLowerCase()));
  const openingBalance = tone === "negative" ? 4200 : 28650;
  return (
    <div className="panel">
      <div className="mb-6">
        <h3 className="page-subtitle">Search by keyword</h3>
        <div className="mt-4 flex flex-wrap items-center gap-4 rounded-2xl border border-slate-200 bg-[#fafafa] p-6">
          <input className="input banking-search" placeholder="Search by keyword" value={query} onChange={(e) => setQuery(e.target.value)} />
          <button className="button-secondary" onClick={() => setQuery("")}>Clear</button>
          <button className="banking-button">Search</button>
        </div>
      </div>
      <div className="mb-4 flex items-center justify-between gap-3">
        <div>
          <p className="text-sm text-slate-500">{filtered.length} of {items.length} results</p>
        </div>
        <div className="flex items-center gap-6 text-sm text-[#4e4b9b]">
          <button>Print</button>
          <button>Export</button>
        </div>
      </div>
      <div className="overflow-auto">
        <table className="banking-table">
          <thead>
            <tr>
              <th>Date</th>
              <th>Description</th>
              <th>Money in</th>
              <th>Money out</th>
              <th>Balance</th>
            </tr>
          </thead>
          <tbody>
            {filtered.map((item) => (
              <tr key={item.txn_id}>
                <td>{item.txn_date}</td>
                <td>
                  <div className="font-medium text-slate-800">{item.merchant}</div>
                  <div className="text-xs text-slate-500">{item.category}</div>
                </td>
                <td>-</td>
                <td>${item.amount_usd.toFixed(2)}</td>
                <td>${toBalance(openingBalance, filtered, item.txn_id).toFixed(2)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
