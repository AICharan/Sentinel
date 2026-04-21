# Demo Scenarios

1. Column rename: `raw_transactions.amount -> amt`
   This is the primary demo. Downstream ETL breaks on `row["amount"]`.

2. Taxonomy change: `Food -> Groceries + Restaurants`
   Shows enum or semantic classification drift.

3. Type change: `txn_date TEXT -> TIMESTAMP`
   Shows downstream formatting and month-bucketing risk.

4. FX column rename: `fx_rates.rate_to_usd -> usd_rate`
   Breaks enrichment and dashboard conversion logic.

5. New required column: `raw_transactions.txn_channel NOT NULL`
   Shows compatibility enforcement and ingestion contract options.
