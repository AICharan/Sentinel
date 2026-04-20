"""Tool schemas (OpenAI function-call format) and Python implementations."""
from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path
from typing import Any, Dict, List

from config import DB_PATH, MAX_QUERY_ROWS
from agent.lineage import blast_radius, downstream, upstream
from simulator.schema import get_connection

# Only allow SELECT / WITH … SELECT; reject any DML / DDL.
_READ_ONLY_FIRST_WORD = re.compile(r"^\s*(SELECT|WITH)\b", re.IGNORECASE)
_FORBIDDEN = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|TRUNCATE|CREATE|REPLACE|ATTACH|DETACH|PRAGMA|VACUUM)\b",
    re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------


def _conn() -> sqlite3.Connection:
    return get_connection(DB_PATH)


def _rows_to_json(rows) -> list[dict]:
    return [{k: r[k] for k in r.keys()} for r in rows]


def _error(msg: str) -> dict:
    return {"error": msg}


# ---------------------------------------------------------------------------
# tool implementations
# ---------------------------------------------------------------------------


def query_table(sql: str) -> dict:
    """Run a read-only SELECT and return up to 100 rows as JSON-serialisable dicts."""
    if not _READ_ONLY_FIRST_WORD.match(sql or ""):
        return _error("SQL must start with SELECT or WITH.")
    if _FORBIDDEN.search(sql or ""):
        return _error("Only read-only SELECT / WITH statements are allowed.")

    conn = _conn()
    try:
        final_sql = sql
        if " LIMIT " not in sql.upper():
            final_sql = f"SELECT * FROM ({sql.rstrip(';')}) AS _q LIMIT {MAX_QUERY_ROWS}"
        rows = conn.execute(final_sql).fetchall()
    except sqlite3.Error as exc:
        return _error(f"SQL error: {exc}")
    finally:
        conn.close()

    result = _rows_to_json(rows)
    return {"row_count": len(result), "rows": result, "truncated": len(result) >= MAX_QUERY_ROWS}


def get_table_schema(table_name: str) -> dict:
    """Return columns, types, row count, and basic per-column stats for a table."""
    if not re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", table_name or ""):
        return _error("Invalid table name.")
    conn = _conn()
    try:
        info = conn.execute(f"PRAGMA table_info({table_name})").fetchall()
        if not info:
            return _error(f"Unknown table: {table_name}")
        columns = [{"name": r["name"], "type": r["type"]} for r in info]
        row_count = conn.execute(f"SELECT COUNT(*) AS n FROM {table_name}").fetchone()["n"]

        stats: Dict[str, Dict[str, Any]] = {}
        for col in columns:
            t = (col["type"] or "").upper()
            cname = col["name"]
            try:
                null_row = conn.execute(
                    f"SELECT SUM(CASE WHEN {cname} IS NULL THEN 1 ELSE 0 END) AS n "
                    f"FROM {table_name}"
                ).fetchone()
                stats[cname] = {"null_count": int(null_row["n"] or 0)}
                if any(x in t for x in ("INT", "REAL", "NUM", "FLOAT", "DOUBLE", "DECIMAL")):
                    agg = conn.execute(
                        f"SELECT MIN({cname}) mn, MAX({cname}) mx, AVG({cname}) av "
                        f"FROM {table_name}"
                    ).fetchone()
                    stats[cname].update({"min": agg["mn"], "max": agg["mx"], "avg": agg["av"]})
                if "TEXT" in t or "DATE" in t or "TIME" in t:
                    agg = conn.execute(
                        f"SELECT MIN({cname}) mn, MAX({cname}) mx FROM {table_name}"
                    ).fetchone()
                    stats[cname].update({"min": agg["mn"], "max": agg["mx"]})
            except sqlite3.Error:
                continue
        return {
            "table": table_name,
            "row_count": row_count,
            "columns": columns,
            "column_stats": stats,
        }
    finally:
        conn.close()


def get_lineage(table_name: str, direction: str = "downstream") -> dict:
    """Return upstream or downstream lineage plus transformation logic for each hop."""
    from agent.lineage import EDGE_TRANSFORMATIONS, TRANSFORMATION_LOGIC
    direction = (direction or "").lower()
    if direction not in ("upstream", "downstream"):
        return _error("direction must be 'upstream' or 'downstream'.")

    if direction == "downstream":
        neighbors = downstream(table_name)
        edges = {
            n: EDGE_TRANSFORMATIONS.get((table_name, n), "data flow")
            for n in neighbors
        }
        return {
            "table": table_name,
            "direct_downstream": neighbors,
            "blast_radius": blast_radius(table_name),
            "edge_transformations": edges,
            "node_logic": TRANSFORMATION_LOGIC.get(table_name, {}),
        }
    neighbors = upstream(table_name)
    edges = {
        n: EDGE_TRANSFORMATIONS.get((n, table_name), "data flow")
        for n in neighbors
    }
    return {
        "table": table_name,
        "direct_upstream": neighbors,
        "edge_transformations": edges,
        "node_logic": TRANSFORMATION_LOGIC.get(table_name, {}),
    }


def compare_snapshots(table_name: str, metric: str = "row_count", window: str = "last") -> dict:
    """Compare a metric between the latest snapshot and an older baseline."""
    conn = _conn()
    try:
        rows = conn.execute(
            """
            SELECT snapshot_at, row_count, metrics_json
            FROM table_snapshots
            WHERE table_name = ?
            ORDER BY snapshot_at DESC
            LIMIT 30
            """,
            (table_name,),
        ).fetchall()
    finally:
        conn.close()
    if not rows:
        return _error(f"No snapshots for {table_name}.")
    snaps = [
        {
            "snapshot_at": r["snapshot_at"],
            "row_count": r["row_count"],
            **json.loads(r["metrics_json"] or "{}"),
        }
        for r in rows
    ]
    current = snaps[0]
    baseline = snaps[1] if len(snaps) > 1 else snaps[0]
    if window == "7d" and len(snaps) >= 3:
        baseline = snaps[-1]

    def _get(m: dict) -> float:
        return float(m.get(metric, 0.0))

    cur_val = _get(current)
    base_val = _get(baseline)
    delta = cur_val - base_val
    pct = (delta / base_val * 100.0) if base_val else None
    return {
        "table": table_name,
        "metric": metric,
        "window": window,
        "current": {"snapshot_at": current["snapshot_at"], "value": cur_val},
        "baseline": {"snapshot_at": baseline["snapshot_at"], "value": base_val},
        "delta": delta,
        "pct_change": pct,
        "history_points": len(snaps),
    }


def check_recent_changes(since: str = "24h") -> dict:
    """Return recent deployment / config events from the change log."""
    amt = 1
    unit = "day"
    m = re.match(r"(\d+)\s*([hd])", (since or "24h").lower())
    if m:
        amt = int(m.group(1))
        unit = "hour" if m.group(2) == "h" else "day"
    modifier = f"-{amt} {unit}s"

    conn = _conn()
    try:
        rows = conn.execute(
            """
            SELECT change_id, changed_at, component, change_type, description, author
            FROM change_log
            WHERE changed_at >= datetime('now', ?)
            ORDER BY changed_at DESC
            LIMIT 50
            """,
            (modifier,),
        ).fetchall()
    finally:
        conn.close()
    return {"since": since, "count": len(rows), "events": _rows_to_json(rows)}


def propose_quarantine(table_name: str, filter_sql: str, reason: str) -> dict:
    """Return a quarantine proposal — human approval required before execution."""
    conn = _conn()
    try:
        try:
            cnt = conn.execute(
                f"SELECT COUNT(*) AS n FROM {table_name} WHERE {filter_sql}"
            ).fetchone()["n"]
        except sqlite3.Error as exc:
            return _error(f"filter_sql invalid: {exc}")
    finally:
        conn.close()
    return {
        "kind": "quarantine",
        "table": table_name,
        "filter_sql": filter_sql,
        "estimated_rows": cnt,
        "reason": reason,
        "status": "proposed",
    }


def propose_fix(description: str, sql_statements: List[str], rationale: str) -> dict:
    """Return a structured fix proposal — human approval required before execution."""
    if not isinstance(sql_statements, list):
        return _error("sql_statements must be a list of strings.")
    clean = [s.strip().rstrip(";") for s in sql_statements if s and s.strip()]
    return {
        "kind": "fix",
        "description": description,
        "sql_statements": clean,
        "rationale": rationale,
        "status": "proposed",
    }


# ---------------------------------------------------------------------------
# dispatcher
# ---------------------------------------------------------------------------


TOOL_IMPLEMENTATIONS = {
    "query_table": query_table,
    "get_table_schema": get_table_schema,
    "get_lineage": get_lineage,
    "compare_snapshots": compare_snapshots,
    "check_recent_changes": check_recent_changes,
    "propose_quarantine": propose_quarantine,
    "propose_fix": propose_fix,
}


def dispatch(tool_name: str, tool_input: dict) -> dict:
    fn = TOOL_IMPLEMENTATIONS.get(tool_name)
    if fn is None:
        return _error(f"Unknown tool: {tool_name}")
    try:
        return fn(**(tool_input or {}))
    except TypeError as exc:
        return _error(f"Bad arguments to {tool_name}: {exc}")
    except Exception as exc:  # noqa: BLE001
        return _error(f"{tool_name} failed: {exc}")


# ---------------------------------------------------------------------------
# OpenAI function-call tool schemas
# ---------------------------------------------------------------------------


TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "query_table",
            "description": (
                "Run a read-only SQL SELECT (or WITH … SELECT) against the SQLite data "
                "warehouse. Returns up to 100 rows. Use this to inspect distributions, "
                "sample rows, and verify hypotheses."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "sql": {
                        "type": "string",
                        "description": "A read-only SELECT statement.",
                    },
                },
                "required": ["sql"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_table_schema",
            "description": (
                "Describe a table: column names, types, row count, and basic summary "
                "statistics (min/max/avg/null counts per column)."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "table_name": {"type": "string"},
                },
                "required": ["table_name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_lineage",
            "description": (
                "Return upstream or downstream lineage for a table, including the "
                "transformation logic at each hop. Use 'downstream' to find blast radius, "
                "'upstream' to trace root causes."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "table_name": {"type": "string"},
                    "direction": {
                        "type": "string",
                        "enum": ["upstream", "downstream"],
                    },
                },
                "required": ["table_name", "direction"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "compare_snapshots",
            "description": (
                "Compare a metric (row_count, sum_amount_usd, null_rate_merchant_id, etc.) "
                "between the latest snapshot and a prior one to quantify drift."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "table_name": {"type": "string"},
                    "metric": {
                        "type": "string",
                        "description": "Metric name: row_count, sum_amount_usd, null_rate_merchant_id, yesterday_total_usd, corporate_row_count.",
                    },
                    "window": {
                        "type": "string",
                        "description": "'last' for the previous snapshot, '7d' for a 7-day baseline.",
                    },
                },
                "required": ["table_name", "metric"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_recent_changes",
            "description": (
                "List recent deployments and config changes from the change log. "
                "ALWAYS call this early — most defects correlate with a recent deploy."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "since": {
                        "type": "string",
                        "description": "Duration string like '24h' or '7d'. Defaults to 24h.",
                    },
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "propose_quarantine",
            "description": (
                "Return a proposal to isolate rows matching filter_sql into a quarantine "
                "table. NOT auto-applied — a human must approve in the UI."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "table_name": {"type": "string"},
                    "filter_sql": {
                        "type": "string",
                        "description": "A WHERE-clause predicate (without the WHERE keyword).",
                    },
                    "reason": {"type": "string"},
                },
                "required": ["table_name", "filter_sql", "reason"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "propose_fix",
            "description": (
                "Return a structured fix proposal with a list of idempotent SQL statements "
                "and a rationale. The UI runs the SQL only after human approval."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "description": {"type": "string"},
                    "sql_statements": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Ordered list of SQL statements that apply the fix.",
                    },
                    "rationale": {"type": "string"},
                },
                "required": ["description", "sql_statements", "rationale"],
            },
        },
    },
]
