"""Deterministic bug injections for the ETL simulator.

Each function mutates the raw layer so that a later :func:`run_pipeline`
call propagates the defect through staging and mart. Bugs are tracked in
``active_bugs`` so the UI can show state and ``reset_bugs`` can undo them.
"""
from __future__ import annotations

import json
import random
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from config import DB_PATH
from simulator.schema import get_connection

random.seed(7)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _record_bug(conn: sqlite3.Connection, name: str, description: str) -> None:
    conn.execute(
        "INSERT OR REPLACE INTO active_bugs (bug_name, injected_at, description) VALUES (?, ?, ?)",
        (name, _now_iso(), description),
    )
    conn.execute(
        """
        INSERT INTO change_log (changed_at, component, change_type, description, author)
        VALUES (?, ?, ?, ?, ?)
        """,
        (_now_iso(), _component_for(name), _type_for(name), description, "deploy-bot"),
    )


def _component_for(bug: str) -> str:
    return {
        "currency_flip": "fx_ingestion_service",
        "duplicate_scd": "dim_customer_builder",
        "timezone_drift": "transaction_ingest",
        "broken_join_key": "account_id_normalizer",
        "null_spike": "merchant_enrichment",
    }.get(bug, "unknown")


def _type_for(bug: str) -> str:
    return {
        "currency_flip": "config_change",
        "duplicate_scd": "schema_change",
        "timezone_drift": "config_change",
        "broken_join_key": "deployment",
        "null_spike": "deployment",
    }.get(bug, "other")


# ---------------------------------------------------------------------------
# 1. currency flip
# ---------------------------------------------------------------------------


def inject_currency_flip(db_path: Path = DB_PATH) -> dict:
    """FX feed started storing rates in cents instead of dollars (x100)."""
    conn = get_connection(db_path)
    try:
        conn.execute("BEGIN")
        conn.execute("UPDATE raw_fx_rates SET rate = rate * 100")
        _record_bug(
            conn,
            "currency_flip",
            "FX ingestion service deploy 2.14.1: rate field changed units from dollars to cents",
        )
        conn.execute("COMMIT")
        return {"bug": "currency_flip", "status": "injected"}
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# 2. duplicate SCD
# ---------------------------------------------------------------------------


def inject_duplicate_scd(db_path: Path = DB_PATH) -> dict:
    """Duplicate corporate customers (and their accounts + transactions) causing joins
    to double-count for the corporate segment."""
    conn = get_connection(db_path)
    try:
        conn.execute("BEGIN")
        corp = conn.execute(
            """
            SELECT customer_id, name, country, segment, kyc_status
            FROM raw_customers
            WHERE segment = 'corporate'
            ORDER BY customer_id
            """
        ).fetchall()
        if not corp:
            conn.execute("ROLLBACK")
            return {"bug": "duplicate_scd", "status": "skipped", "reason": "no corporate customers"}

        dup_ids = []
        for row in corp:
            dup_id = row["customer_id"]
            new_id = dup_id + "_DUP"
            dup_ids.append(dup_id)
            conn.execute(
                """
                INSERT OR REPLACE INTO raw_customers (customer_id, name, country, segment, kyc_status)
                VALUES (?, ?, ?, ?, ?)
                """,
                (new_id, row["name"], row["country"], row["segment"], row["kyc_status"]),
            )
            accounts = conn.execute(
                "SELECT account_id FROM raw_accounts WHERE customer_id = ?",
                (dup_id,),
            ).fetchall()
            for a in accounts:
                new_account_id = a["account_id"] + "_DUP"
                conn.execute(
                    """
                    INSERT OR REPLACE INTO raw_accounts
                    (account_id, customer_id, account_type, opened_date, status)
                    VALUES (?, ?, 'business', date('now','-365 days'), 'active')
                    """,
                    (new_account_id, new_id),
                )
                conn.execute(
                    """
                    INSERT OR REPLACE INTO raw_transactions
                    SELECT
                        txn_id || '_DUP' AS txn_id,
                        ? AS account_id,
                        amount, currency, txn_timestamp, merchant_id, txn_type, raw_payload
                    FROM raw_transactions
                    WHERE account_id = ?
                    """,
                    (new_account_id, a["account_id"]),
                )

        _record_bug(
            conn,
            "duplicate_scd",
            f"dim_customer_builder: {len(corp)} corporate customers duplicated, double-counting their transactions",
        )
        conn.execute("COMMIT")
        return {"bug": "duplicate_scd", "status": "injected", "n_duplicated": len(corp)}
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# 3. timezone drift
# ---------------------------------------------------------------------------


def inject_timezone_drift(db_path: Path = DB_PATH) -> dict:
    """Shift last 7 days of txn_timestamp by -26 hours (pushes them off their day buckets).

    Demo-sized: the shift is large enough that daily aggregates reshape visibly.
    """
    conn = get_connection(db_path)
    try:
        conn.execute("BEGIN")
        conn.execute(
            """
            UPDATE raw_transactions
            SET txn_timestamp = datetime(txn_timestamp, '-26 hours')
            WHERE txn_timestamp >= datetime('now', '-7 days')
            """
        )
        _record_bug(
            conn,
            "timezone_drift",
            "transaction_ingest config change: timestamps from the last 7 days shifted by -26h",
        )
        conn.execute("COMMIT")
        return {"bug": "timezone_drift", "status": "injected"}
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# 4. broken join key
# ---------------------------------------------------------------------------


def inject_broken_join_key(db_path: Path = DB_PATH) -> dict:
    """Insert an extra leading zero into account_id on last 10 days of transactions.

    Real account_ids are seeded as ``A0000123``; the normalizer 'fix' inserts an
    additional zero right after the ``A`` prefix, producing ``A00000123``. The join
    against ``raw_accounts`` (which still uses the original 8-char format) silently
    drops every affected row.
    """
    conn = get_connection(db_path)
    try:
        conn.execute("BEGIN")
        cutoff = (datetime.now(timezone.utc) - timedelta(days=10)).isoformat()
        conn.execute(
            """
            UPDATE raw_transactions
            SET account_id = 'A0' || substr(account_id, 2)
            WHERE txn_timestamp >= ?
              AND account_id LIKE 'A_______'
            """,
            (cutoff,),
        )
        _record_bug(
            conn,
            "broken_join_key",
            "account_id_normalizer v1.8.0: account_id format gained an extra leading zero (last 10 days)",
        )
        conn.execute("COMMIT")
        return {"bug": "broken_join_key", "status": "injected"}
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# 5. null spike
# ---------------------------------------------------------------------------


def inject_null_spike(db_path: Path = DB_PATH) -> dict:
    """Null out merchant_id on 50% of transactions from the last 10 days."""
    conn = get_connection(db_path)
    try:
        conn.execute("BEGIN")
        cutoff = (datetime.now(timezone.utc) - timedelta(days=10)).isoformat()
        conn.execute(
            """
            UPDATE raw_transactions
            SET merchant_id = NULL
            WHERE txn_timestamp >= ?
              AND (ABS(RANDOM()) % 2) = 0
            """,
            (cutoff,),
        )
        _record_bug(
            conn,
            "null_spike",
            "merchant_enrichment v3.2.0: enrichment service timing out, dropping merchant_id (last 10 days)",
        )
        conn.execute("COMMIT")
        return {"bug": "null_spike", "status": "injected"}
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# reset
# ---------------------------------------------------------------------------


def reset_bugs(db_path: Path = DB_PATH) -> dict:
    """Remove all injected defects by rebuilding the raw layer from a clean seed."""
    from simulator.seed import seed_all

    seed_all(db_path)
    conn = get_connection(db_path)
    try:
        conn.execute("DELETE FROM active_bugs")
        conn.execute("DELETE FROM signals")
        conn.execute("DELETE FROM raw_transactions_quarantine")
        conn.execute(
            """
            INSERT INTO change_log (changed_at, component, change_type, description, author)
            VALUES (?, ?, ?, ?, ?)
            """,
            (_now_iso(), "sentinel", "reset", "All injected bugs reset; raw layer reseeded.", "sentinel"),
        )
    finally:
        conn.close()
    return {"status": "reset"}


BUG_CATALOG = {
    "currency_flip": inject_currency_flip,
    "duplicate_scd": inject_duplicate_scd,
    "timezone_drift": inject_timezone_drift,
    "broken_join_key": inject_broken_join_key,
    "null_spike": inject_null_spike,
}

BUG_DESCRIPTIONS = {
    "currency_flip": "FX feed flips to cents — revenue inflates ~100x silently.",
    "duplicate_scd": "Duplicate dim_customer row — joins double-count one customer.",
    "timezone_drift": "Recent timestamps shift -2h — daily aggregates miss data.",
    "broken_join_key": "Leading zero on account_id — silent join drops.",
    "null_spike": "50% merchant_id NULLs on recent rows — classic null spike.",
}
