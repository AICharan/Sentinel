"""Shared UI helpers used across tabs."""
from __future__ import annotations

import json
from datetime import datetime
from typing import Iterable

import pandas as pd
import streamlit as st

from simulator.schema import get_connection


SEVERITY_COLORS = {"HIGH": "#ff4d4f", "MEDIUM": "#faad14", "LOW": "#52c41a"}


def fetch_df(query: str, params: tuple = ()) -> pd.DataFrame:
    conn = get_connection()
    try:
        return pd.read_sql_query(query, conn, params=params)
    finally:
        conn.close()


def severity_badge(severity: str) -> str:
    color = SEVERITY_COLORS.get(severity, "#8c8c8c")
    return (
        f"<span style='background:{color};color:white;padding:2px 8px;"
        f"border-radius:10px;font-size:11px;font-weight:600;'>{severity}</span>"
    )


def health_badge(status: str) -> str:
    colors = {"green": "#52c41a", "yellow": "#faad14", "red": "#ff4d4f"}
    labels = {"green": "HEALTHY", "yellow": "WARNING", "red": "ALERT"}
    color = colors.get(status, "#8c8c8c")
    label = labels.get(status, status.upper())
    return (
        f"<span style='background:{color};color:white;padding:2px 10px;"
        f"border-radius:10px;font-size:11px;font-weight:600;'>{label}</span>"
    )


def format_timestamp(iso_str: str) -> str:
    if not iso_str:
        return "—"
    try:
        return datetime.fromisoformat(iso_str.replace("Z", "+00:00")).strftime(
            "%Y-%m-%d %H:%M:%S UTC"
        )
    except Exception:
        return iso_str


def pretty_json(obj) -> str:
    return json.dumps(obj, indent=2, default=str)


def active_bugs() -> list[dict]:
    df = fetch_df(
        "SELECT bug_name, injected_at, description FROM active_bugs ORDER BY injected_at DESC"
    )
    if df.empty:
        return []
    return df.to_dict(orient="records")


def latest_signals(limit: int = 25) -> list[dict]:
    df = fetch_df(
        """
        SELECT signal_id, detected_at, table_name, metric, observed_value,
               baseline_value, severity, details, investigated
        FROM signals ORDER BY detected_at DESC LIMIT ?
        """,
        (limit,),
    )
    return df.to_dict(orient="records")


def table_row_count(table: str) -> int:
    try:
        conn = get_connection()
        r = conn.execute(f"SELECT COUNT(*) AS n FROM {table}").fetchone()
        return int(r["n"] or 0)
    finally:
        conn.close()


def yesterday_revenue_usd() -> float:
    df = fetch_df(
        """
        SELECT SUM(total_amount_usd) AS total
        FROM agg_daily_revenue_by_segment
        WHERE txn_date = date('now', '-1 day')
        """
    )
    if df.empty or pd.isna(df.iloc[0]["total"]):
        return 0.0
    return float(df.iloc[0]["total"])


def recent_revenue_usd(days: int = 7) -> float:
    df = fetch_df(
        """
        SELECT SUM(total_amount_usd) AS total
        FROM agg_daily_revenue_by_segment
        WHERE txn_date >= date('now', ?)
        """,
        (f"-{days} days",),
    )
    if df.empty or pd.isna(df.iloc[0]["total"]):
        return 0.0
    return float(df.iloc[0]["total"])


def etl_run_history(limit: int = 10) -> pd.DataFrame:
    return fetch_df(
        """
        SELECT run_id, stage, started_at, finished_at, rows_in, rows_out, status
        FROM etl_runs ORDER BY run_id DESC LIMIT ?
        """,
        (limit,),
    )


def table_health_for(table: str) -> str:
    """Return 'green', 'yellow', or 'red' based on open signals on this table."""
    df = fetch_df(
        "SELECT severity FROM signals WHERE table_name = ? ORDER BY detected_at DESC LIMIT 5",
        (table,),
    )
    if df.empty:
        return "green"
    severities = set(df["severity"].tolist())
    if "HIGH" in severities:
        return "red"
    if "MEDIUM" in severities:
        return "yellow"
    return "green"


def investigations_last() -> dict | None:
    df = fetch_df(
        """
        SELECT investigation_id, started_at, finished_at, trace_json, final_report_json,
               input_tokens, output_tokens
        FROM investigation_log ORDER BY investigation_id DESC LIMIT 1
        """
    )
    if df.empty:
        return None
    row = df.iloc[0].to_dict()
    row["trace"] = json.loads(row.get("trace_json") or "[]")
    row["final_report"] = json.loads(row.get("final_report_json") or "null")
    return row
