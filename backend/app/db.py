from __future__ import annotations

from contextlib import contextmanager

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Connection

from app.config import DATABASE_URL

engine = create_engine(DATABASE_URL, future=True)

DDL = [
    """
    CREATE TABLE IF NOT EXISTS users (
      user_id TEXT PRIMARY KEY,
      name TEXT NOT NULL,
      email TEXT NOT NULL,
      home_currency TEXT NOT NULL DEFAULT 'USD'
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS raw_transactions (
      txn_id TEXT PRIMARY KEY,
      user_id TEXT NOT NULL,
      amount REAL NOT NULL,
      currency TEXT NOT NULL,
      merchant TEXT NOT NULL,
      category TEXT NOT NULL,
      txn_date TEXT NOT NULL,
      FOREIGN KEY (user_id) REFERENCES users(user_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS fx_rates (
      currency TEXT PRIMARY KEY,
      rate_to_usd REAL NOT NULL,
      effective_date TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS cleaned_transactions (
      txn_id TEXT PRIMARY KEY,
      user_id TEXT NOT NULL,
      amount REAL NOT NULL,
      currency TEXT NOT NULL,
      merchant TEXT NOT NULL,
      category TEXT NOT NULL,
      txn_date TEXT NOT NULL,
      is_duplicate INTEGER NOT NULL DEFAULT 0
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS enriched_transactions (
      txn_id TEXT PRIMARY KEY,
      user_id TEXT NOT NULL,
      amount REAL NOT NULL,
      currency TEXT NOT NULL,
      amount_usd REAL NOT NULL,
      merchant TEXT NOT NULL,
      category TEXT NOT NULL,
      normalized_category TEXT NOT NULL,
      txn_date TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS user_spend_profile (
      user_id TEXT NOT NULL,
      category TEXT NOT NULL,
      month TEXT NOT NULL,
      total_usd REAL NOT NULL,
      txn_count INTEGER NOT NULL,
      PRIMARY KEY (user_id, category, month)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS monthly_summary (
      user_id TEXT NOT NULL,
      month TEXT NOT NULL,
      total_spend_usd REAL NOT NULL,
      PRIMARY KEY (user_id, month)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS snapshots (
      id TEXT PRIMARY KEY,
      timestamp TEXT NOT NULL,
      triggered_by_change TEXT NOT NULL,
      status TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS agent_runs (
      id TEXT PRIMARY KEY,
      timestamp TEXT NOT NULL,
      change_json TEXT NOT NULL,
      trace_json TEXT NOT NULL,
      status TEXT NOT NULL
    )
    """,
]


@contextmanager
def db_connect() -> Connection:
    with engine.begin() as connection:
        yield connection


def init_db() -> None:
    with engine.begin() as connection:
        for stmt in DDL:
            connection.execute(text(stmt))


def fetch_all(query: str, params: dict | None = None) -> list[dict]:
    with engine.connect() as connection:
        rows = connection.execute(text(query), params or {})
        return [dict(row._mapping) for row in rows]


def fetch_one(query: str, params: dict | None = None) -> dict | None:
    rows = fetch_all(query, params)
    return rows[0] if rows else None
