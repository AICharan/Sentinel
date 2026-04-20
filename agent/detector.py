"""Lightweight anomaly detection that produces ``Signal`` rows for the agent."""
from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from config import DB_PATH
from simulator.schema import get_connection

CHECK_TABLES = [
    "raw_transactions",
    "stg_transactions",
    "fact_transactions",
    "dim_customer",
    "agg_daily_revenue_by_segment",
]


@dataclass
class Signal:
    table: str
    metric: str
    observed: float
    baseline: float
    severity: str
    detected_at: str
    details: str

    def as_dict(self) -> dict:
        return {
            "table": self.table,
            "metric": self.metric,
            "observed_value": self.observed,
            "baseline_value": self.baseline,
            "severity": self.severity,
            "detected_at": self.detected_at,
            "details": self.details,
        }


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _pct_change(observed: float, baseline: float) -> float:
    if baseline == 0:
        return 0.0 if observed == 0 else 100.0
    return (observed - baseline) / baseline * 100.0


def _latest_snapshot(conn: sqlite3.Connection, table: str) -> Optional[dict]:
    row = conn.execute(
        """
        SELECT row_count, metrics_json
        FROM table_snapshots
        WHERE table_name = ?
        ORDER BY snapshot_at DESC
        LIMIT 1
        """,
        (table,),
    ).fetchone()
    if row is None:
        return None
    metrics = json.loads(row["metrics_json"] or "{}")
    metrics["row_count"] = row["row_count"]
    return metrics


def _baseline_snapshot(conn: sqlite3.Connection, table: str) -> Optional[dict]:
    # The second-most-recent snapshot serves as the pre-bug baseline.
    rows = conn.execute(
        """
        SELECT row_count, metrics_json
        FROM table_snapshots
        WHERE table_name = ?
        ORDER BY snapshot_at DESC
        LIMIT 10
        """,
        (table,),
    ).fetchall()
    if len(rows) < 2:
        return None
    row = rows[1]
    metrics = json.loads(row["metrics_json"] or "{}")
    metrics["row_count"] = row["row_count"]
    return metrics


def _severity(pct: float, big: float = 30.0, huge: float = 100.0) -> str:
    p = abs(pct)
    if p >= huge:
        return "HIGH"
    if p >= big:
        return "MEDIUM"
    return "LOW"


def _check_row_count(conn: sqlite3.Connection, table: str, signals: List[Signal]) -> None:
    curr = _latest_snapshot(conn, table)
    base = _baseline_snapshot(conn, table)
    if not curr or not base:
        return
    observed = float(curr["row_count"])
    baseline = float(base["row_count"])
    pct = _pct_change(observed, baseline)
    if abs(pct) >= 20.0 and baseline > 0:
        signals.append(
            Signal(
                table=table,
                metric="row_count",
                observed=observed,
                baseline=baseline,
                severity=_severity(pct, big=20, huge=40),
                detected_at=_now_iso(),
                details=f"Row count changed {pct:+.1f}% vs. previous run.",
            )
        )


def _check_sum_metric(
    conn: sqlite3.Connection,
    table: str,
    metric_key: str,
    signals: List[Signal],
    label: str,
) -> None:
    curr = _latest_snapshot(conn, table)
    base = _baseline_snapshot(conn, table)
    if not curr or not base:
        return
    observed = float(curr.get(metric_key, 0.0))
    baseline = float(base.get(metric_key, 0.0))
    if baseline == 0:
        return
    pct = _pct_change(observed, baseline)
    if abs(pct) >= 30.0:
        signals.append(
            Signal(
                table=table,
                metric=label,
                observed=observed,
                baseline=baseline,
                severity=_severity(pct),
                detected_at=_now_iso(),
                details=f"{label} changed {pct:+.1f}% vs. previous run.",
            )
        )


def _check_null_rate(conn: sqlite3.Connection, table: str, signals: List[Signal]) -> None:
    curr = _latest_snapshot(conn, table)
    base = _baseline_snapshot(conn, table)
    if not curr or not base:
        return
    o = float(curr.get("null_rate_merchant_id", 0.0))
    b = float(base.get("null_rate_merchant_id", 0.0))
    delta = (o - b) * 100.0
    if abs(delta) >= 10.0:
        signals.append(
            Signal(
                table=table,
                metric="null_rate_merchant_id",
                observed=o,
                baseline=b,
                severity=_severity(delta, big=10, huge=25),
                detected_at=_now_iso(),
                details=f"Null rate on merchant_id shifted by {delta:+.1f} pp.",
            )
        )


def persist_signals(conn: sqlite3.Connection, signals: List[Signal]) -> None:
    for s in signals:
        conn.execute(
            """
            INSERT INTO signals
            (detected_at, table_name, metric, observed_value, baseline_value, severity, details)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                s.detected_at,
                s.table,
                s.metric,
                float(s.observed),
                float(s.baseline),
                s.severity,
                s.details,
            ),
        )


def _check_partition_metric(
    conn: sqlite3.Connection,
    table: str,
    metric_key: str,
    signals: List[Signal],
    label: str,
    threshold_pct: float = 25.0,
) -> None:
    curr = _latest_snapshot(conn, table)
    base = _baseline_snapshot(conn, table)
    if not curr or not base:
        return
    if metric_key not in curr or metric_key not in base:
        return
    observed = float(curr.get(metric_key, 0.0))
    baseline = float(base.get(metric_key, 0.0))
    if baseline == 0 and observed == 0:
        return
    pct = _pct_change(observed, baseline)
    if abs(pct) >= threshold_pct:
        signals.append(
            Signal(
                table=table,
                metric=label,
                observed=observed,
                baseline=baseline,
                severity=_severity(pct, big=threshold_pct, huge=threshold_pct * 2),
                detected_at=_now_iso(),
                details=f"{label} changed {pct:+.1f}% vs. previous run.",
            )
        )


def _check_partition_null_rate(
    conn: sqlite3.Connection,
    table: str,
    metric_key: str,
    signals: List[Signal],
    label: str,
) -> None:
    curr = _latest_snapshot(conn, table)
    base = _baseline_snapshot(conn, table)
    if not curr or not base:
        return
    if metric_key not in curr:
        return
    o = float(curr.get(metric_key, 0.0))
    b = float(base.get(metric_key, 0.0))
    delta_pp = (o - b) * 100.0
    if abs(delta_pp) >= 5.0:
        signals.append(
            Signal(
                table=table,
                metric=label,
                observed=o,
                baseline=b,
                severity=_severity(delta_pp, big=5, huge=20),
                detected_at=_now_iso(),
                details=f"{label} shifted by {delta_pp:+.1f} pp vs. previous run.",
            )
        )


def run_detection(db_path: Path = DB_PATH) -> List[Signal]:
    conn = get_connection(db_path)
    signals: List[Signal] = []
    try:
        for table in CHECK_TABLES:
            _check_row_count(conn, table, signals)
        _check_sum_metric(conn, "stg_transactions", "sum_amount_usd", signals, "sum_amount_usd")
        _check_sum_metric(
            conn, "fact_transactions", "sum_amount_usd", signals, "sum_amount_usd"
        )
        _check_sum_metric(
            conn,
            "agg_daily_revenue_by_segment",
            "sum_amount_usd",
            signals,
            "sum_amount_usd",
        )
        _check_null_rate(conn, "fact_transactions", signals)

        # per-partition (recent-window) checks catch subtle, windowed defects
        _check_partition_metric(
            conn, "fact_transactions", "recent_24h_row_count", signals,
            "recent_24h_row_count",
        )
        _check_partition_metric(
            conn, "stg_transactions", "recent_24h_row_count", signals,
            "recent_24h_row_count",
        )
        _check_partition_metric(
            conn, "raw_transactions", "recent_24h_row_count", signals,
            "recent_24h_row_count",
        )
        _check_partition_metric(
            conn, "agg_daily_revenue_by_segment", "yesterday_total_usd", signals,
            "yesterday_total_usd",
        )
        _check_partition_metric(
            conn, "fact_transactions", "corporate_row_count", signals,
            "corporate_segment_row_count", threshold_pct=25.0,
        )
        _check_partition_metric(
            conn, "fact_transactions", "corporate_sum_amount_usd", signals,
            "corporate_segment_sum_usd", threshold_pct=25.0,
        )
        _check_partition_null_rate(
            conn, "raw_transactions", "recent_7d_null_rate_merchant_id", signals,
            "null_rate_merchant_id_7d",
        )

        persist_signals(conn, signals)
    finally:
        conn.close()
    return signals


def list_open_signals(db_path: Path = DB_PATH, limit: int = 25) -> List[dict]:
    conn = get_connection(db_path)
    try:
        rows = conn.execute(
            """
            SELECT signal_id, detected_at, table_name, metric, observed_value,
                   baseline_value, severity, details, investigated
            FROM signals
            ORDER BY detected_at DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    finally:
        conn.close()
    return [dict(r) for r in rows]
