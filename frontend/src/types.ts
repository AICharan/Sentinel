export type TraceEvent = {
  step: string;
  title: string;
  status: string;
  detail: string;
  timestamp: string;
};

export type UserSummary = {
  user: { user_id: string; name: string; home_currency: string };
  current_month: { month: string; total_spend_usd: number };
  top_category: { category: string; total_usd: number };
  financial_outlook: { label: string; tone: string; headline: string };
  posture_metrics: { positive_total: number; risk_total: number; overall_total: number };
};

export type Transaction = {
  txn_id: string;
  merchant: string;
  category: string;
  currency: string;
  amount: number;
  amount_usd: number;
  txn_date: string;
};

export type SpendProfile = {
  categories: { category: string; total_usd: number; txn_count: number }[];
  monthly: { month: string; total_spend_usd: number }[];
};

export type GraphNode = {
  id: string;
  type: string;
  status: string;
  file?: string;
  table?: string;
  reads?: string[];
  writes?: string[];
};

export type GraphEdge = {
  source: string;
  target: string;
  label: string;
};

export type ChangePayload = {
  change_type: string;
  table: string;
  old_name?: string | null;
  new_name?: string | null;
  old_type?: string | null;
  new_type?: string | null;
  confidence?: number;
  trace?: TraceEvent[];
};

export type Impact = {
  affected_nodes: string[];
  affected_files: string[];
  affected_consumer_views: string[];
  estimated_rows_impacted: number;
  severity: string;
  plain_english: string;
  confidence: number;
  trace: TraceEvent[];
};

export type FixOption = {
  id: string;
  title: string;
  description: string;
  confidence: number;
  estimated_risk: string;
  strategy: string;
  file_edits: { path: string; before: string; after: string }[];
};

export type Snapshot = {
  id: string;
  timestamp: string;
  triggered_by_change: string;
  status: string;
};

export type TestResult = {
  ok: boolean;
  summary: string;
  details: string;
  tests: string[];
};
