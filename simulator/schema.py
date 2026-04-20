"""DDL for all Sentinel tables. Run :func:`create_all` on startup."""
from __future__ import annotations

import sqlite3
from pathlib import Path

from config import DB_PATH

DDL = [
    # --- raw layer -----------------------------------------------------------
    """
    CREATE TABLE IF NOT EXISTS raw_transactions (
        txn_id TEXT PRIMARY KEY,
        account_id TEXT,
        amount REAL,
        currency TEXT,
        txn_timestamp TEXT,
        merchant_id TEXT,
        txn_type TEXT,
        raw_payload TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS raw_accounts (
        account_id TEXT PRIMARY KEY,
        customer_id TEXT,
        account_type TEXT,
        opened_date TEXT,
        status TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS raw_customers (
        customer_id TEXT PRIMARY KEY,
        name TEXT,
        country TEXT,
        segment TEXT,
        kyc_status TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS raw_fx_rates (
        currency_pair TEXT PRIMARY KEY,
        rate REAL,
        as_of_timestamp TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS raw_merchants (
        merchant_id TEXT PRIMARY KEY,
        merchant_name TEXT,
        mcc_code TEXT,
        category TEXT
    )
    """,
    # --- staging layer -------------------------------------------------------
    """
    CREATE TABLE IF NOT EXISTS stg_transactions (
        txn_id TEXT PRIMARY KEY,
        account_id TEXT,
        amount REAL,
        currency TEXT,
        amount_usd REAL,
        txn_timestamp TEXT,
        merchant_id TEXT,
        txn_type TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS stg_accounts (
        account_id TEXT PRIMARY KEY,
        customer_id TEXT,
        account_type TEXT,
        opened_date TEXT,
        status TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS stg_customers (
        customer_id TEXT PRIMARY KEY,
        name TEXT,
        country TEXT,
        segment TEXT,
        kyc_status TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS stg_merchants (
        merchant_id TEXT PRIMARY KEY,
        merchant_name TEXT,
        mcc_code TEXT,
        category TEXT
    )
    """,
    # --- mart layer ----------------------------------------------------------
    """
    CREATE TABLE IF NOT EXISTS fact_transactions (
        txn_id TEXT,
        account_id TEXT,
        customer_id TEXT,
        segment TEXT,
        country TEXT,
        merchant_id TEXT,
        merchant_category TEXT,
        amount_usd REAL,
        txn_timestamp TEXT,
        txn_type TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS dim_customer (
        customer_id TEXT,
        name TEXT,
        country TEXT,
        segment TEXT,
        kyc_status TEXT,
        effective_from TEXT,
        effective_to TEXT,
        is_current INTEGER
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS agg_daily_revenue_by_segment (
        txn_date TEXT,
        segment TEXT,
        total_amount_usd REAL,
        txn_count INTEGER,
        PRIMARY KEY (txn_date, segment)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS agg_fraud_risk_score (
        customer_id TEXT PRIMARY KEY,
        score REAL,
        last_updated TEXT
    )
    """,
    # --- meta layer ----------------------------------------------------------
    """
    CREATE TABLE IF NOT EXISTS etl_runs (
        run_id INTEGER PRIMARY KEY AUTOINCREMENT,
        stage TEXT,
        started_at TEXT,
        finished_at TEXT,
        rows_in INTEGER,
        rows_out INTEGER,
        status TEXT,
        notes TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS signals (
        signal_id INTEGER PRIMARY KEY AUTOINCREMENT,
        detected_at TEXT,
        table_name TEXT,
        metric TEXT,
        observed_value REAL,
        baseline_value REAL,
        severity TEXT,
        details TEXT,
        investigated INTEGER DEFAULT 0
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS change_log (
        change_id INTEGER PRIMARY KEY AUTOINCREMENT,
        changed_at TEXT,
        component TEXT,
        change_type TEXT,
        description TEXT,
        author TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS table_snapshots (
        snapshot_id INTEGER PRIMARY KEY AUTOINCREMENT,
        snapshot_at TEXT,
        table_name TEXT,
        row_count INTEGER,
        metrics_json TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS active_bugs (
        bug_name TEXT PRIMARY KEY,
        injected_at TEXT,
        description TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS investigation_log (
        investigation_id INTEGER PRIMARY KEY AUTOINCREMENT,
        started_at TEXT,
        finished_at TEXT,
        signal_id INTEGER,
        trace_json TEXT,
        final_report_json TEXT,
        input_tokens INTEGER,
        output_tokens INTEGER
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS raw_transactions_quarantine (
        txn_id TEXT PRIMARY KEY,
        account_id TEXT,
        amount REAL,
        currency TEXT,
        txn_timestamp TEXT,
        merchant_id TEXT,
        txn_type TEXT,
        raw_payload TEXT,
        quarantined_at TEXT,
        reason TEXT
    )
    """,
]


def get_connection(db_path: Path = DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path, timeout=30, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def create_all(db_path: Path = DB_PATH) -> None:
    conn = get_connection(db_path)
    try:
        for stmt in DDL:
            conn.execute(stmt)
    finally:
        conn.close()


ALL_TABLES = [
    "raw_transactions", "raw_accounts", "raw_customers", "raw_fx_rates", "raw_merchants",
    "stg_transactions", "stg_accounts", "stg_customers", "stg_merchants",
    "fact_transactions", "dim_customer",
    "agg_daily_revenue_by_segment", "agg_fraud_risk_score",
]
