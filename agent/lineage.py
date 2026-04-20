"""Lineage graph definition, traversal helpers, and transformation logic metadata.

The LINEAGE dict captures *which* tables feed *which* tables.
TRANSFORMATION_LOGIC describes *how* each table is produced (what SQL/operations happen).
EDGE_TRANSFORMATIONS labels each hop with the key transformation applied.
"""
from __future__ import annotations

from typing import Dict, List, Set

# ---------------------------------------------------------------------------
# directed dependency graph
# ---------------------------------------------------------------------------

LINEAGE: Dict[str, List[str]] = {
    "raw_transactions": ["stg_transactions"],
    "raw_accounts": ["stg_accounts"],
    "raw_customers": ["stg_customers", "dim_customer"],
    "raw_fx_rates": ["stg_transactions"],
    "raw_merchants": ["stg_merchants"],
    "stg_transactions": ["fact_transactions"],
    "stg_accounts": ["fact_transactions"],
    "stg_customers": ["fact_transactions", "dim_customer"],
    "stg_merchants": ["fact_transactions"],
    "fact_transactions": ["agg_daily_revenue_by_segment", "agg_fraud_risk_score"],
    "dim_customer": ["agg_fraud_risk_score", "fact_transactions"],
    "agg_daily_revenue_by_segment": ["CFO Dashboard", "Finance Monthly Report"],
    "agg_fraud_risk_score": ["Fraud ML Model v2"],
}

LAYERS = {
    "raw": {"raw_transactions", "raw_accounts", "raw_customers", "raw_fx_rates", "raw_merchants"},
    "staging": {"stg_transactions", "stg_accounts", "stg_customers", "stg_merchants"},
    "mart": {"fact_transactions", "dim_customer", "agg_daily_revenue_by_segment", "agg_fraud_risk_score"},
    "consumer": {"CFO Dashboard", "Finance Monthly Report", "Fraud ML Model v2"},
}

# ---------------------------------------------------------------------------
# transformation logic: what each node produces and how
# ---------------------------------------------------------------------------

TRANSFORMATION_LOGIC: Dict[str, dict] = {
    "raw_transactions": {
        "layer": "raw",
        "description": "Point-of-entry: raw transaction records ingested from the core banking system.",
        "transformations": [],
        "key_columns": ["txn_id", "account_id", "amount", "currency", "txn_timestamp", "merchant_id", "txn_type"],
        "sensitivity": "High — any upstream format or unit change propagates to every downstream table.",
    },
    "raw_fx_rates": {
        "layer": "raw",
        "description": "Currency exchange rates sourced from the FX feed service. Rate is the multiplier to convert 1 unit of the currency to USD.",
        "transformations": [],
        "key_columns": ["currency_pair", "rate", "as_of_timestamp"],
        "sensitivity": "Critical — a unit error here inflates/deflates all monetary aggregates.",
    },
    "raw_accounts": {
        "layer": "raw",
        "description": "Raw account master data from the account management system.",
        "transformations": [],
        "key_columns": ["account_id", "customer_id", "account_type", "status"],
        "sensitivity": "High — account_id format changes silently break joins in fact_transactions.",
    },
    "raw_customers": {
        "layer": "raw",
        "description": "Raw customer master records including segment and KYC status.",
        "transformations": [],
        "key_columns": ["customer_id", "name", "country", "segment", "kyc_status"],
        "sensitivity": "Medium — duplicates here double-count segment-level aggregates.",
    },
    "raw_merchants": {
        "layer": "raw",
        "description": "Merchant reference data with MCC codes and category labels.",
        "transformations": [],
        "key_columns": ["merchant_id", "merchant_name", "mcc_code", "category"],
        "sensitivity": "Low — NULL merchant_id reduces enrichment quality but does not drop rows.",
    },
    "stg_transactions": {
        "layer": "staging",
        "description": "Cleaned, type-validated, and USD-normalised transaction records.",
        "transformations": [
            {
                "kind": "JOIN",
                "sql": "LEFT JOIN raw_fx_rates ON t.currency || '/USD' = fx.currency_pair",
                "detail": "Attaches the FX rate for each transaction's currency.",
                "risk": "If rate units change (e.g. cents → dollars), amount_usd inflates 100×.",
            },
            {
                "kind": "COMPUTE",
                "sql": "amount_usd = ROUND(t.amount * COALESCE(fx.rate, 1.0), 4)",
                "detail": "Converts native-currency amount to USD. Defaults to 1.0 for USD rows.",
                "risk": "Silent multiplication — no bounds check; anomaly only visible via distribution.",
            },
            {
                "kind": "VALIDATE",
                "sql": "Type casting + ISO-8601 timestamp normalisation",
                "detail": "Enforces column types; rejects malformed timestamps.",
                "risk": "TZ config changes shift timestamps; rows may land on wrong date buckets.",
            },
        ],
        "key_columns": ["txn_id", "account_id", "amount_usd", "txn_timestamp"],
        "sensitivity": "Critical — the amount_usd column is the monetary source for all aggregates.",
    },
    "stg_accounts": {
        "layer": "staging",
        "description": "Deduplicated, standardised account records.",
        "transformations": [
            {"kind": "DEDUPE", "sql": "SELECT DISTINCT account_id, ...", "detail": "Removes duplicate raw account rows.", "risk": "Low."},
        ],
        "key_columns": ["account_id", "customer_id", "account_type", "status"],
        "sensitivity": "High — account_id format must match raw_transactions exactly for the INNER JOIN.",
    },
    "stg_customers": {
        "layer": "staging",
        "description": "Deduplicated, standardised customer records.",
        "transformations": [
            {"kind": "DEDUPE", "sql": "SELECT DISTINCT customer_id, ...", "detail": "Removes duplicate customer rows.", "risk": "Medium — if upstream inserts phantom duplicates, they flow through."},
        ],
        "key_columns": ["customer_id", "segment", "country", "kyc_status"],
        "sensitivity": "Medium — segment label is the grouping key for all revenue aggregates.",
    },
    "stg_merchants": {
        "layer": "staging",
        "description": "Deduplicated merchant records with normalised MCC codes.",
        "transformations": [
            {"kind": "DEDUPE", "sql": "SELECT DISTINCT merchant_id, ...", "detail": "Removes duplicate merchant rows.", "risk": "Low."},
        ],
        "key_columns": ["merchant_id", "mcc_code", "category"],
        "sensitivity": "Low — LEFT JOIN in fact means NULL merchant does not drop transaction rows.",
    },
    "fact_transactions": {
        "layer": "mart",
        "description": "Central fact table: fully denormalised transactions joined with customer and merchant dimensions. Single source of truth for all monetary reporting.",
        "transformations": [
            {
                "kind": "INNER JOIN",
                "sql": "INNER JOIN stg_accounts a ON a.account_id = t.account_id",
                "detail": "Resolves customer_id from account. INNER = rows with unmatched account_id are silently dropped.",
                "risk": "account_id format change drops affected rows — no error, just missing data.",
            },
            {
                "kind": "INNER JOIN",
                "sql": "INNER JOIN dim_customer c ON c.customer_id = a.customer_id AND c.is_current = 1",
                "detail": "Resolves segment and country. INNER = rows without a current dim row are silently dropped.",
                "risk": "Duplicate dim rows double-count all transactions for that customer.",
            },
            {
                "kind": "LEFT JOIN",
                "sql": "LEFT JOIN stg_merchants m ON m.merchant_id = t.merchant_id",
                "detail": "Enriches merchant_category. LEFT = NULL merchant_id rows are retained.",
                "risk": "High null rate reduces merchant-level analytics quality.",
            },
            {
                "kind": "ENRICH",
                "sql": "SELECT c.segment, c.country, m.category ...",
                "detail": "Adds denormalised dimension attributes to every transaction row.",
                "risk": "Stale dim attributes (e.g. segment change) silently mis-classify transactions.",
            },
        ],
        "key_columns": ["txn_id", "customer_id", "segment", "amount_usd", "txn_timestamp"],
        "sensitivity": "Critical — all revenue aggregates and the CFO Dashboard derive from this table.",
    },
    "dim_customer": {
        "layer": "mart",
        "description": "Slowly-changing dimension (SCD Type 2) tracking historical customer attributes.",
        "transformations": [
            {
                "kind": "SCD2",
                "sql": "effective_from / effective_to / is_current pattern",
                "detail": "Preserves historical snapshots; is_current=1 marks the live row.",
                "risk": "Duplicate inserts with is_current=1 cause fact_transactions to double-count.",
            },
        ],
        "key_columns": ["customer_id", "segment", "kyc_status", "effective_from", "is_current"],
        "sensitivity": "High — duplicate current rows in this table are a classic SCD bug that inflates aggregates.",
    },
    "agg_daily_revenue_by_segment": {
        "layer": "mart",
        "description": "Pre-aggregated daily revenue by customer segment. Primary feed for the CFO Dashboard and Finance Monthly Report.",
        "transformations": [
            {
                "kind": "AGGREGATE",
                "sql": "GROUP BY substr(txn_timestamp, 1, 10), segment",
                "detail": "Truncates timestamp to date; groups by date and customer segment.",
                "risk": "Timezone shifts move transactions across date boundaries, inflating one day and deflating another.",
            },
            {
                "kind": "METRIC",
                "sql": "SUM(amount_usd) AS total_amount_usd, COUNT(*) AS txn_count",
                "detail": "Computes total revenue and transaction volume per cell.",
                "risk": "Any amount_usd error (FX, SCD dup) is amplified via SUM.",
            },
        ],
        "key_columns": ["txn_date", "segment", "total_amount_usd", "txn_count"],
        "sensitivity": "Critical — directly drives the CFO Dashboard number visible to executives.",
    },
    "agg_fraud_risk_score": {
        "layer": "mart",
        "description": "Per-customer rolling fraud risk score. Input feature for the Fraud ML Model v2.",
        "transformations": [
            {
                "kind": "AGGREGATE",
                "sql": "GROUP BY customer_id",
                "detail": "Aggregates all transaction history per customer.",
                "risk": "Double-counted transactions (SCD dup) inflate average amounts and therefore scores.",
            },
            {
                "kind": "SCORE",
                "sql": "MIN(100, AVG(amount_usd)/500*10 + CASE WHEN MAX(amount_usd) > 10000 THEN 30 ELSE 0 END)",
                "detail": "Heuristic score: higher avg/max amount → higher risk.",
                "risk": "100× FX error pushes all customers to score=100, poisoning the ML model's training data.",
            },
        ],
        "key_columns": ["customer_id", "score", "last_updated"],
        "sensitivity": "High — feeds the Fraud ML Model; systematic bias corrupts fraud detection.",
    },
    "CFO Dashboard": {
        "layer": "consumer",
        "description": "Executive revenue dashboard. Displays yesterday's and rolling 7-day revenue by segment.",
        "transformations": [],
        "key_columns": [],
        "sensitivity": "Business-critical — wrong numbers here trigger executive escalations.",
    },
    "Finance Monthly Report": {
        "layer": "consumer",
        "description": "Automated monthly P&L report sent to finance regulators.",
        "transformations": [],
        "key_columns": [],
        "sensitivity": "Regulatory — inaccurate reports may require restatement.",
    },
    "Fraud ML Model v2": {
        "layer": "consumer",
        "description": "Machine learning model that scores transaction fraud risk. Retrained weekly on agg_fraud_risk_score.",
        "transformations": [],
        "key_columns": [],
        "sensitivity": "High — poisoned training data silently degrades fraud detection accuracy.",
    },
}

# ---------------------------------------------------------------------------
# edge labels: what transformation happens on each data-flow hop
# ---------------------------------------------------------------------------

EDGE_TRANSFORMATIONS: Dict[tuple, str] = {
    ("raw_transactions", "stg_transactions"): "Type cast + ISO-8601 timestamp normalisation",
    ("raw_fx_rates", "stg_transactions"): "LEFT JOIN on currency||'/USD'; multiplied into amount_usd",
    ("raw_accounts", "stg_accounts"): "Dedup + status standardisation",
    ("raw_customers", "stg_customers"): "Dedup + segment normalisation",
    ("raw_customers", "dim_customer"): "SCD Type-2 insert with effective_from/to",
    ("raw_merchants", "stg_merchants"): "Dedup + MCC code normalisation",
    ("stg_transactions", "fact_transactions"): "INNER JOIN — unmatched account_id rows dropped",
    ("stg_accounts", "fact_transactions"): "INNER JOIN resolves customer_id from account",
    ("stg_customers", "fact_transactions"): "Enriches segment + country attributes",
    ("stg_customers", "dim_customer"): "Feeds SCD2 insert logic",
    ("stg_merchants", "fact_transactions"): "LEFT JOIN enriches merchant_category (NULLs kept)",
    ("dim_customer", "fact_transactions"): "INNER JOIN on is_current=1 (dups double-count rows)",
    ("dim_customer", "agg_fraud_risk_score"): "Provides segment metadata for scoring",
    ("fact_transactions", "agg_daily_revenue_by_segment"): "GROUP BY date+segment; SUM(amount_usd)",
    ("fact_transactions", "agg_fraud_risk_score"): "GROUP BY customer; rolling risk formula",
    ("agg_daily_revenue_by_segment", "CFO Dashboard"): "Direct read — yesterday + 7-day rollup",
    ("agg_daily_revenue_by_segment", "Finance Monthly Report"): "Monthly SUM aggregation",
    ("agg_fraud_risk_score", "Fraud ML Model v2"): "Weekly feature export for model retraining",
}


# ---------------------------------------------------------------------------
# graph traversal
# ---------------------------------------------------------------------------


def downstream(table: str) -> List[str]:
    return list(LINEAGE.get(table, []))


def upstream(table: str) -> List[str]:
    return [src for src, targets in LINEAGE.items() if table in targets]


def blast_radius(table: str) -> List[str]:
    visited: Set[str] = set()
    stack = list(downstream(table))
    while stack:
        node = stack.pop()
        if node in visited:
            continue
        visited.add(node)
        stack.extend(downstream(node))
    return sorted(visited)


def upstream_radius(table: str) -> List[str]:
    visited: Set[str] = set()
    stack = list(upstream(table))
    while stack:
        node = stack.pop()
        if node in visited:
            continue
        visited.add(node)
        stack.extend(upstream(node))
    return sorted(visited)


def all_nodes() -> List[str]:
    nodes: Set[str] = set(LINEAGE.keys())
    for targets in LINEAGE.values():
        nodes.update(targets)
    return sorted(nodes)


def node_layer(table: str) -> str:
    for layer, members in LAYERS.items():
        if table in members:
            return layer
    return "consumer"
