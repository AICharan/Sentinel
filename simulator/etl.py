"""ETL pipeline: raw → staging → mart."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from config import DB_PATH
from simulator.schema import get_connection

# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _log_start(conn: sqlite3.Connection, stage: str) -> int:
    cur = conn.execute(
        "INSERT INTO etl_runs (stage, started_at, status) VALUES (?, ?, 'running')",
        (stage, _now_iso()),
    )
    return cur.lastrowid


def _log_finish(
    conn: sqlite3.Connection,
    run_id: int,
    rows_in: int,
    rows_out: int,
    status: str = "success",
    notes: str = "",
) -> None:
    conn.execute(
        """
        UPDATE etl_runs
        SET finished_at = ?, rows_in = ?, rows_out = ?, status = ?, notes = ?
        WHERE run_id = ?
        """,
        (_now_iso(), rows_in, rows_out, status, notes, run_id),
    )


def _count(conn: sqlite3.Connection, table: str) -> int:
    row = conn.execute(f"SELECT COUNT(*) AS n FROM {table}").fetchone()
    return int(row["n"] or 0) if row else 0


# ---------------------------------------------------------------------------
# staging stage
# ---------------------------------------------------------------------------


def run_staging(conn: sqlite3.Connection) -> dict:
    run_id = _log_start(conn, "staging")
    rows_in = _count(conn, "raw_transactions")

    conn.execute("DELETE FROM stg_accounts")
    conn.execute("DELETE FROM stg_customers")
    conn.execute("DELETE FROM stg_merchants")
    conn.execute("DELETE FROM stg_transactions")

    conn.execute(
        """
        INSERT INTO stg_accounts
        SELECT account_id, customer_id, account_type, opened_date, status
        FROM raw_accounts
        """
    )
    conn.execute(
        """
        INSERT INTO stg_customers
        SELECT customer_id, name, country, segment, kyc_status
        FROM raw_customers
        """
    )
    conn.execute(
        """
        INSERT INTO stg_merchants
        SELECT merchant_id, merchant_name, mcc_code, category
        FROM raw_merchants
        """
    )

    # Transactions join fx rates. Rates stored as <CCY>/USD (rate to USD).
    conn.execute(
        """
        INSERT INTO stg_transactions
        SELECT
            t.txn_id,
            t.account_id,
            t.amount,
            t.currency,
            ROUND(t.amount * COALESCE(fx.rate, 1.0), 4) AS amount_usd,
            t.txn_timestamp,
            t.merchant_id,
            t.txn_type
        FROM raw_transactions t
        LEFT JOIN raw_fx_rates fx
          ON fx.currency_pair = t.currency || '/USD'
        """
    )
    rows_out = _count(conn, "stg_transactions")
    _log_finish(conn, run_id, rows_in, rows_out)
    return {"stage": "staging", "rows_in": rows_in, "rows_out": rows_out}


# ---------------------------------------------------------------------------
# mart stage
# ---------------------------------------------------------------------------


def run_mart(conn: sqlite3.Connection) -> dict:
    run_id = _log_start(conn, "mart")
    rows_in = _count(conn, "stg_transactions")

    conn.execute("DELETE FROM fact_transactions")
    conn.execute("DELETE FROM dim_customer")
    conn.execute("DELETE FROM agg_daily_revenue_by_segment")
    conn.execute("DELETE FROM agg_fraud_risk_score")

    # dim_customer built from staging (may be intentionally duplicated by bug)
    conn.execute(
        """
        INSERT INTO dim_customer
        SELECT
            customer_id,
            name,
            country,
            segment,
            kyc_status,
            datetime('now', '-30 days') AS effective_from,
            NULL AS effective_to,
            1 AS is_current
        FROM stg_customers
        """
    )

    conn.execute(
        """
        INSERT INTO fact_transactions
        SELECT
            t.txn_id,
            t.account_id,
            a.customer_id,
            c.segment,
            c.country,
            t.merchant_id,
            m.category AS merchant_category,
            t.amount_usd,
            t.txn_timestamp,
            t.txn_type
        FROM stg_transactions t
        INNER JOIN stg_accounts a ON a.account_id = t.account_id
        INNER JOIN dim_customer c ON c.customer_id = a.customer_id AND c.is_current = 1
        LEFT JOIN stg_merchants m ON m.merchant_id = t.merchant_id
        """
    )

    conn.execute(
        """
        INSERT INTO agg_daily_revenue_by_segment (txn_date, segment, total_amount_usd, txn_count)
        SELECT
            substr(txn_timestamp, 1, 10) AS txn_date,
            segment,
            SUM(amount_usd) AS total_amount_usd,
            COUNT(*) AS txn_count
        FROM fact_transactions
        GROUP BY txn_date, segment
        """
    )

    conn.execute(
        """
        INSERT INTO agg_fraud_risk_score (customer_id, score, last_updated)
        SELECT
            customer_id,
            ROUND(MIN(100.0, AVG(amount_usd) / 500.0 * 10.0
                + CASE WHEN MAX(amount_usd) > 10000 THEN 30 ELSE 0 END), 2) AS score,
            datetime('now')
        FROM fact_transactions
        GROUP BY customer_id
        """
    )

    rows_out = _count(conn, "fact_transactions")
    _log_finish(conn, run_id, rows_in, rows_out)
    return {"stage": "mart", "rows_in": rows_in, "rows_out": rows_out}


# ---------------------------------------------------------------------------
# snapshots (used by detector baseline)
# ---------------------------------------------------------------------------


def snapshot_metrics(conn: sqlite3.Connection) -> None:
    now = _now_iso()
    for table in [
        "raw_transactions", "raw_fx_rates", "raw_accounts", "raw_customers", "raw_merchants",
        "stg_transactions", "fact_transactions", "dim_customer",
        "agg_daily_revenue_by_segment", "agg_fraud_risk_score",
    ]:
        row_count = _count(conn, table)
        metrics = {"row_count": row_count}

        if table == "stg_transactions":
            row = conn.execute(
                "SELECT SUM(amount_usd) AS total, AVG(amount_usd) AS avg FROM stg_transactions"
            ).fetchone()
            metrics["sum_amount_usd"] = float(row["total"] or 0.0)
            metrics["avg_amount_usd"] = float(row["avg"] or 0.0)
            # recent-partition metrics so subtle, windowed bugs can be detected
            row = conn.execute(
                """
                SELECT COUNT(*) AS n, COALESCE(SUM(amount_usd), 0) AS s
                FROM stg_transactions
                WHERE txn_timestamp >= datetime('now', '-1 day')
                """
            ).fetchone()
            metrics["recent_24h_row_count"] = int(row["n"] or 0)
            metrics["recent_24h_sum_amount_usd"] = float(row["s"] or 0.0)

        if table == "fact_transactions":
            row = conn.execute(
                "SELECT SUM(amount_usd) AS total FROM fact_transactions"
            ).fetchone()
            metrics["sum_amount_usd"] = float(row["total"] or 0.0)
            row = conn.execute(
                "SELECT SUM(CASE WHEN merchant_id IS NULL THEN 1 ELSE 0 END)*1.0/COUNT(*) AS nr "
                "FROM fact_transactions"
            ).fetchone()
            metrics["null_rate_merchant_id"] = float(row["nr"] or 0.0)
            # segment-level totals for SCD dup detection
            row = conn.execute(
                """
                SELECT COALESCE(SUM(amount_usd), 0) AS s, COUNT(*) AS c
                FROM fact_transactions WHERE segment = 'corporate'
                """
            ).fetchone()
            metrics["corporate_sum_amount_usd"] = float(row["s"] or 0.0)
            metrics["corporate_row_count"] = int(row["c"] or 0)
            row = conn.execute(
                """
                SELECT COUNT(*) AS n
                FROM fact_transactions
                WHERE txn_timestamp >= datetime('now', '-1 day')
                """
            ).fetchone()
            metrics["recent_24h_row_count"] = int(row["n"] or 0)

        if table == "agg_daily_revenue_by_segment":
            row = conn.execute(
                "SELECT SUM(total_amount_usd) AS total FROM agg_daily_revenue_by_segment"
            ).fetchone()
            metrics["sum_amount_usd"] = float(row["total"] or 0.0)
            row = conn.execute(
                """
                SELECT COALESCE(SUM(total_amount_usd), 0) AS s
                FROM agg_daily_revenue_by_segment
                WHERE txn_date = date('now', '-1 day')
                """
            ).fetchone()
            metrics["yesterday_total_usd"] = float(row["s"] or 0.0)

        if table == "raw_transactions":
            row = conn.execute(
                """
                SELECT SUM(CASE WHEN merchant_id IS NULL THEN 1 ELSE 0 END)*1.0/NULLIF(COUNT(*),0) AS nr
                FROM raw_transactions
                WHERE txn_timestamp >= datetime('now', '-7 days')
                """
            ).fetchone()
            metrics["recent_7d_null_rate_merchant_id"] = float(row["nr"] or 0.0)
            row = conn.execute(
                """
                SELECT COUNT(*) AS n FROM raw_transactions
                WHERE txn_timestamp >= datetime('now', '-1 day')
                """
            ).fetchone()
            metrics["recent_24h_row_count"] = int(row["n"] or 0)

        conn.execute(
            """
            INSERT INTO table_snapshots (snapshot_at, table_name, row_count, metrics_json)
            VALUES (?, ?, ?, ?)
            """,
            (now, table, row_count, json.dumps(metrics)),
        )


# ---------------------------------------------------------------------------
# top-level
# ---------------------------------------------------------------------------


def run_pipeline(db_path: Path = DB_PATH) -> dict:
    """Execute staging → mart, then snapshot metrics."""
    conn = get_connection(db_path)
    try:
        conn.execute("BEGIN")
        st = run_staging(conn)
        mt = run_mart(conn)
        snapshot_metrics(conn)
        conn.execute("COMMIT")
        return {"staging": st, "mart": mt}
    except Exception as exc:
        conn.execute("ROLLBACK")
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    print(run_pipeline())
