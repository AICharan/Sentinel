# Sentinel — AI Agent for ETL Data Quality Monitoring

Sentinel is an LLM-powered data engineer that watches a simulated banking ETL
pipeline, detects semantic data-quality bugs (the kind that slip past null
checks and schema validators), maps every data flow and transformation step
into an interactive lineage graph, traces blast radius, and proposes — or
applies — fixes. Everything runs locally on a laptop against SQLite, with
OpenAI GPT-4.1 (via function calling) as the reasoning engine.

> **Hackathon context:** "Codex-Powered ETL Impact Analysis and Auto-Remediation."
> Built in one day to show **change detected → impact analysed → fix generated → test validated**
> across a realistic multi-layer ETL pipeline.

---

## The problem

Traditional DQ tools catch schema drift and null spikes but miss **semantic**
defects: a currency unit flip, a leading-zero reformat on a join key, a
timezone config change, a silent SCD duplicate. These reach production, hit
CFO dashboards and ML models, and cost real money.

Sentinel reasons about data like a human data engineer would — it reads the
change log, queries suspicious tables, compares snapshots, traces lineage, and
proposes concrete remediation.

---

## Quick start

```bash
# 1. install
pip install -r requirements.txt

# 2. add your OpenAI key
cp .env.example .env
#   then edit .env and set OPENAI_API_KEY=sk-...

# 3. run
streamlit run app.py
```

The first launch seeds ~200k synthetic transactions + runs the ETL (≈20s).
Subsequent launches open instantly.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                       Streamlit UI (4 tabs)                         │
│  Pipeline Monitor · Investigation Feed · Lineage · Chat             │
└────────────────────────────┬────────────────────────────────────────┘
                             │
         ┌───────────────────┼────────────────────┐
         ▼                   ▼                    ▼
  ┌─────────────┐    ┌──────────────┐     ┌──────────────┐
  │  ETL runner │    │   Detector    │     │ Sentinel Agent│
  │ (simulator) │──► │ (anomalies →  │────►│  GPT-4.1 +   │
  │             │    │   signals)    │     │  7 tools      │
  └──────┬──────┘    └──────┬───────┘     └──────┬───────┘
         │                  │                    │
         ▼                  ▼                    ▼
  ┌─────────────────────────────────────────────────────┐
  │                 SQLite (sentinel.db)                │
  │  raw_* → stg_* → fact/dim/agg   + meta + logs       │
  └─────────────────────────────────────────────────────┘
```

**Agent tools** (`agent/tools.py`)

| Tool | Purpose |
| ---- | ------- |
| `query_table(sql)`            | read-only SELECT, ≤100 rows |
| `get_table_schema(table)`     | columns, types, row count, per-column stats |
| `get_lineage(table, dir)`     | upstream / downstream / blast radius + transformation metadata |
| `compare_snapshots(t, m, w)`  | metric delta vs. history |
| `check_recent_changes(since)` | recent deploys & config events |
| `propose_quarantine(...)`     | structured proposal (UI approval) |
| `propose_fix(...)`            | structured proposal (UI approval) |

---

## Transformation logic graph

The **Lineage & Blast Radius** tab (Tab 3) shows two views:

**DAG View** — interactive graph where each node is a table/consumer, each edge
is labelled with the key transformation applied (e.g. *"LEFT JOIN on
currency||'/USD'; multiplied into amount_usd"*, *"INNER JOIN — unmatched
account_id rows dropped"*). Nodes are coloured by health status; impacted nodes
light up amber when a signal is selected.

**Transformation Logic tab** — full table of every ETL step across all tables:
step kind (JOIN, COMPUTE, AGGREGATE, SCD2, …), the exact SQL, what it does, and
the failure mode if it goes wrong. Also shows the complete edge transformation
map.

Each node's detail panel (click "Inspect node") shows:
- Layer and description
- Sensitivity rating (Critical / High / Medium / Low)
- All transformation steps with SQL and risk notes
- Incoming data-flow edges with transformation labels

---

## Bug catalog

| Bug | What breaks | What Sentinel should find |
| --- | ----------- | ------------------------- |
| **Currency flip**    | FX rates stored in cents — `amount_usd` inflates 100× | Recent config change to `fx_ingestion_service`; stg_transactions sum up 100×; propose reverting rate conversion |
| **Duplicate SCD**    | All corporate customers duplicated in dim_customer — fact rows double-count | corporate_row_count spike on fact_transactions; dup customer ids in dim; propose de-dup fix |
| **Timezone drift**   | Last 7d timestamps shifted -26h across date boundaries | Daily aggregate rows wrong; yesterday_total drops; propose timestamp correction |
| **Broken join key**  | Extra leading zero on account_id breaks INNER JOIN silently | fact_transactions row count drops ~33%; orphan raw rows; propose stripping the extra prefix |
| **Null spike**       | 50% merchant_id NULLs on last 10d rows | null_rate on merchant_id jumps; classic case — quarantine + re-enrich |

Each bug is reversible via **Reset bugs** in the sidebar.

---

## 3-minute demo script

```
[0:00]  Open app → Pipeline Monitor tab.
        "This is Sentinel. It watches a simulated bank's ETL — 200k
         transactions, 5k customers, the usual fact/dim/agg tables.
         Everything green."

[0:20]  Point at the CFO Dashboard in the sidebar.
        "Yesterday's revenue: $4.2M. Normal."

[0:30]  Click 'Inject · Currency Flip' in the sidebar.
        The ETL re-runs automatically.
        CFO Dashboard reads $420M. Red alerts appear in Pipeline Monitor.
        "A currency feed just started returning rates in cents instead of
         dollars. Every validator passed — the values are numerically
         valid. But revenue looks 100x wrong."

[1:00]  Switch to Investigation Feed. Click the signal's Investigate →
        on Pipeline Monitor (or hit ▶ Run).
        Watch Sentinel stream its reasoning:
          • check_recent_changes → finds the FX ingestion deploy
          • get_lineage → traces transformation path raw_fx_rates → stg_transactions → fact
          • compare_snapshots on stg_transactions sum_amount_usd (+9900%)
          • proposes quarantine + fix with exact SQL.

[2:00]  Switch to Lineage & Blast Radius. Pick the active signal.
        Click 'Transformation Logic' tab — show the exact SQL step where
        amount_usd = amount × rate is computed and the risk note.
        "3 downstream tables, CFO Dashboard, Finance Monthly Report,
         and Fraud ML Model v2 all affected."

[2:30]  Back to Investigation Feed. Click 'Approve All Proposals'.
        ETL re-runs. CFO Dashboard snaps back to $4.2M.

[3:00]  Chat tab. Click the 'What happened to yesterday's revenue?' chip.
        Sentinel gives a natural-language incident recap.
```

---

## Project layout

```
sentinel/
├── app.py                     Streamlit entry point + sidebar
├── config.py                  constants, paths, model
├── requirements.txt
├── .env.example
├── simulator/
│   ├── schema.py              DDL for every table
│   ├── seed.py                Faker-driven synthetic data
│   ├── etl.py                 raw → stg → mart + partition snapshots
│   └── bugs.py                5 deterministic defects + reset
├── agent/
│   ├── sentinel.py            OpenAI function-calling agent loop
│   ├── tools.py               7 tool schemas + implementations
│   ├── detector.py            row-count / sum / null-rate / partition checks
│   ├── lineage.py             DAG + transformation logic + edge metadata
│   └── prompts.py             system prompts
├── ui/
│   ├── pipeline_monitor.py    Tab 1
│   ├── investigation_feed.py  Tab 2 — streaming agent trace
│   ├── lineage_view.py        Tab 3 — DAG + transformation logic panels
│   ├── chat.py                Tab 4
│   └── components.py          shared widgets & queries
└── tests/
    └── test_smoke.py          "does it run" checks
```

---

## How Codex accelerated this build

- Scaffolded the 20+ file project in minutes.
- Generated the DDL, deterministic bug injections, and fix-proposal SQL.
- Built the complete transformation logic catalogue across all ETL steps.
- Drafted the OpenAI function-call schemas and the agent loop.
- Wrote realistic synthetic banking data distributions.

---

## Troubleshooting

- **OPENAI_API_KEY error.** Copy `.env.example` to `.env` and add your key.
- **Agent runs slow.** Shrink `N_TRANSACTIONS` in `config.py` to 50k.
  A single investigation typically completes in 10–25s with GPT-4.1.
- **Streamlit-agraph warning.** Run `pip install streamlit-agraph`. The
  Lineage tab falls back to JSON if it's missing.

---

## License

MIT, hackathon build. No warranty.

