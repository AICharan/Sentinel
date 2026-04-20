"""Sentinel API server for the React frontend.

This module replaces the Streamlit runtime path for hackathon compliance.
"""
from __future__ import annotations

import json
import re
import sqlite3
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from agent.detector import run_detection
from agent.lineage import EDGE_TRANSFORMATIONS, LAYERS, LINEAGE, TRANSFORMATION_LOGIC, all_nodes, blast_radius, node_layer
from agent.sentinel import chat_once, run_investigation_to_list
from config import PRICE_INPUT_PER_1K, PRICE_OUTPUT_PER_1K
from simulator.bugs import BUG_CATALOG, BUG_DESCRIPTIONS, reset_bugs
from simulator.etl import run_pipeline
from simulator.schema import ALL_TABLES, create_all, get_connection
from simulator.seed import seed_all


TABLE_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
ALLOWED_TABLES = set(ALL_TABLES)


class ChatRequest(BaseModel):
    messages: list[dict[str, Any]] = Field(default_factory=list)


class InvestigationRequest(BaseModel):
    signal_id: int


class QuarantineRequest(BaseModel):
    table: str
    filter_sql: str
    reason: str = ""


class FixRequest(BaseModel):
    sql_statements: list[str]


app = FastAPI(title="Sentinel API", version="2.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _fetch_all(query: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
    conn = get_connection()
    try:
        rows = conn.execute(query, params).fetchall()
        return [{k: r[k] for k in r.keys()} for r in rows]
    finally:
        conn.close()


def _fetch_one(query: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
    rows = _fetch_all(query, params)
    return rows[0] if rows else None


def _safe_count(table_name: str) -> int:
    if not TABLE_NAME_RE.match(table_name) or table_name not in ALLOWED_TABLES:
        return 0
    row = _fetch_one(f"SELECT COUNT(*) AS n FROM {table_name}")
    return int((row or {}).get("n") or 0)


def _table_health(table_name: str) -> str:
    rows = _fetch_all(
        "SELECT severity FROM signals WHERE table_name = ? ORDER BY detected_at DESC LIMIT 5",
        (table_name,),
    )
    if not rows:
        return "green"
    severities = {r["severity"] for r in rows}
    if "HIGH" in severities:
        return "red"
    if "MEDIUM" in severities:
        return "yellow"
    return "green"


def _recent_revenue(days: int) -> float:
    row = _fetch_one(
        """
        SELECT SUM(total_amount_usd) AS total
        FROM agg_daily_revenue_by_segment
        WHERE txn_date >= date('now', ?)
        """,
        (f"-{days} days",),
    )
    if not row or row["total"] is None:
        return 0.0
    return float(row["total"])


def _yesterday_revenue() -> float:
    row = _fetch_one(
        """
        SELECT SUM(total_amount_usd) AS total
        FROM agg_daily_revenue_by_segment
        WHERE txn_date = date('now', '-1 day')
        """
    )
    if not row or row["total"] is None:
        return 0.0
    return float(row["total"])


def _active_bugs() -> list[dict[str, Any]]:
    return _fetch_all(
        "SELECT bug_name, injected_at, description FROM active_bugs ORDER BY injected_at DESC"
    )


def _extract_proposals(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for ev in events:
        if ev.get("kind") != "tool_result":
            continue
        payload = ev.get("payload", {})
        name = payload.get("name")
        result = payload.get("result", {})
        if not isinstance(result, dict):
            continue
        if name == "propose_quarantine" and result.get("kind") == "quarantine":
            out.append(result)
        if name == "propose_fix" and result.get("kind") == "fix":
            out.append(result)
    return out


def _bootstrap() -> dict[str, Any]:
    create_all()
    raw_count = _safe_count("raw_transactions")
    if raw_count == 0:
        seed_all()
        run_pipeline()
        run_detection()
        return {"bootstrapped": True, "seeded": True}
    return {"bootstrapped": True, "seeded": False}


@app.on_event("startup")
def _on_startup() -> None:
    _bootstrap()


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {"ok": True}


@app.get("/api/llm-status")
def llm_status() -> dict[str, Any]:
    from config import MODEL, OPENAI_API_KEY

    key = OPENAI_API_KEY or ""
    return {
        "has_api_key": bool(key),
        "key_prefix": key[:7] if key else "",
        "model": MODEL,
    }


@app.post("/api/bootstrap")
def bootstrap() -> dict[str, Any]:
    return _bootstrap()


@app.get("/api/meta")
def meta() -> dict[str, Any]:
    return {
        "bugs": BUG_DESCRIPTIONS,
        "layers": {k: sorted(v) for k, v in LAYERS.items()},
        "example_prompts": [
            "What happened to yesterday's revenue?",
            "Why is fact_transactions showing duplicates?",
            "Show me the blast radius of the current incident.",
            "Summarize open signals and recommend next actions.",
        ],
    }


@app.get("/api/dashboard")
def dashboard() -> dict[str, Any]:
    yesterday = _yesterday_revenue()
    seven_day = _recent_revenue(7)
    open_signals = int((_fetch_one("SELECT COUNT(*) AS n FROM signals WHERE investigated = 0") or {"n": 0})["n"] or 0)
    high_signals = int((_fetch_one("SELECT COUNT(*) AS n FROM signals WHERE severity='HIGH' AND investigated = 0") or {"n": 0})["n"] or 0)

    usage = _fetch_one("SELECT SUM(input_tokens) AS ti, SUM(output_tokens) AS to_ FROM investigation_log") or {"ti": 0, "to_": 0}
    ti = int(usage.get("ti") or 0)
    to_ = int(usage.get("to_") or 0)
    cost = ti / 1000 * PRICE_INPUT_PER_1K + to_ / 1000 * PRICE_OUTPUT_PER_1K
    prevented = high_signals * 10_000

    expected = 4_000_000
    is_anomaly = yesterday > expected * 5 or (yesterday > 0 and yesterday < expected * 0.2)
    cfo_status = "ANOMALY" if is_anomaly else "NORMAL"

    return {
        "kpis": {
            "revenue_yesterday": yesterday,
            "revenue_7d": seven_day,
            "open_signals": open_signals,
            "high_signals": high_signals,
        },
        "cfo": {
            "yesterday_revenue": yesterday,
            "status": cfo_status,
            "is_anomaly": is_anomaly,
        },
        "token_meter": {
            "input_tokens": ti,
            "output_tokens": to_,
            "cost_usd": round(cost, 4),
            "prevented_usd": prevented,
        },
        "active_bugs": _active_bugs(),
    }


@app.get("/api/layers")
def layers() -> dict[str, Any]:
    last_run = _fetch_one(
        "SELECT finished_at FROM etl_runs WHERE status='success' ORDER BY run_id DESC LIMIT 1"
    )
    last_finished_at = None if not last_run else last_run["finished_at"]

    result: dict[str, list[dict[str, Any]]] = {}
    for layer, tables in LAYERS.items():
        result[layer] = []
        for table in sorted(tables):
            result[layer].append(
                {
                    "table": table,
                    "row_count": _safe_count(table),
                    "health": _table_health(table),
                    "last_run_at": last_finished_at,
                }
            )
    return result


@app.get("/api/signals")
def signals(limit: int = 20) -> dict[str, Any]:
    lim = max(1, min(limit, 100))
    rows = _fetch_all(
        """
        SELECT signal_id, detected_at, table_name, metric, observed_value,
               baseline_value, severity, details, investigated
        FROM signals ORDER BY detected_at DESC LIMIT ?
        """,
        (lim,),
    )
    return {"items": rows}


@app.get("/api/etl-history")
def etl_history(limit: int = 10) -> dict[str, Any]:
    lim = max(1, min(limit, 100))
    rows = _fetch_all(
        """
        SELECT run_id, stage, started_at, finished_at, rows_in, rows_out, status
        FROM etl_runs ORDER BY run_id DESC LIMIT ?
        """,
        (lim,),
    )
    return {"items": rows}


@app.post("/api/pipeline/run")
def run_pipeline_endpoint() -> dict[str, Any]:
    etl = run_pipeline()
    found = run_detection()
    return {"etl": etl, "signals_detected": len(found)}


@app.post("/api/bugs/inject/{bug_name}")
def inject_bug(bug_name: str) -> dict[str, Any]:
    if bug_name not in BUG_CATALOG:
        raise HTTPException(status_code=404, detail=f"Unknown bug '{bug_name}'")
    BUG_CATALOG[bug_name]()
    run_pipeline()
    found = run_detection()
    return {"bug": bug_name, "status": "injected", "signals_detected": len(found)}


@app.post("/api/bugs/reset")
def reset_bugs_endpoint() -> dict[str, Any]:
    reset_result = reset_bugs()
    etl = run_pipeline()
    found = run_detection()
    return {"reset": reset_result, "etl": etl, "signals_detected": len(found)}


@app.post("/api/investigations/run")
def run_investigation_endpoint(req: InvestigationRequest) -> dict[str, Any]:
    signal = _fetch_one(
        """
        SELECT signal_id, detected_at, table_name, metric, observed_value,
               baseline_value, severity, details, investigated
        FROM signals WHERE signal_id = ?
        """,
        (req.signal_id,),
    )
    if not signal:
        raise HTTPException(status_code=404, detail="Signal not found")
    events = run_investigation_to_list(signal)
    return {"signal": signal, "events": events, "proposals": _extract_proposals(events)}


@app.get("/api/investigations/latest")
def latest_investigation() -> dict[str, Any]:
    row = _fetch_one(
        """
        SELECT investigation_id, started_at, finished_at, trace_json, final_report_json,
               input_tokens, output_tokens
        FROM investigation_log ORDER BY investigation_id DESC LIMIT 1
        """
    )
    if not row:
        return {"item": None}
    return {
        "item": {
            "investigation_id": row["investigation_id"],
            "started_at": row["started_at"],
            "finished_at": row["finished_at"],
            "trace": json.loads(row.get("trace_json") or "[]"),
            "final_report": json.loads(row.get("final_report_json") or "null"),
            "input_tokens": row.get("input_tokens") or 0,
            "output_tokens": row.get("output_tokens") or 0,
        }
    }


@app.post("/api/proposals/quarantine")
def approve_quarantine(req: QuarantineRequest) -> dict[str, Any]:
    if req.table not in ALLOWED_TABLES:
        raise HTTPException(status_code=400, detail="Invalid table name")
    conn = get_connection()
    try:
        conn.execute("BEGIN")
        if req.table == "raw_transactions":
            conn.execute(
                f"""
                INSERT OR REPLACE INTO raw_transactions_quarantine
                SELECT txn_id, account_id, amount, currency, txn_timestamp,
                       merchant_id, txn_type, raw_payload,
                       datetime('now') AS quarantined_at, ? AS reason
                FROM raw_transactions WHERE {req.filter_sql}
                """,
                (req.reason,),
            )
            moved = conn.execute(
                f"SELECT COUNT(*) AS n FROM raw_transactions WHERE {req.filter_sql}"
            ).fetchone()["n"]
            conn.execute(f"DELETE FROM raw_transactions WHERE {req.filter_sql}")
            conn.execute("COMMIT")
            run_pipeline()
            found = run_detection()
            return {"quarantined_rows": int(moved), "signals_detected": len(found)}

        removed = conn.execute(
            f"SELECT COUNT(*) AS n FROM {req.table} WHERE {req.filter_sql}"
        ).fetchone()["n"]
        conn.execute(f"DELETE FROM {req.table} WHERE {req.filter_sql}")
        conn.execute("COMMIT")
        run_pipeline()
        found = run_detection()
        return {"deleted_rows": int(removed), "signals_detected": len(found)}
    except sqlite3.Error as exc:
        conn.execute("ROLLBACK")
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        conn.close()


@app.post("/api/proposals/fix")
def approve_fix(req: FixRequest) -> dict[str, Any]:
    statements = [s.strip().rstrip(";") for s in req.sql_statements if s and s.strip()]
    if not statements:
        raise HTTPException(status_code=400, detail="No SQL statements provided")

    conn = get_connection()
    applied: list[dict[str, Any]] = []
    try:
        conn.execute("BEGIN")
        for stmt in statements:
            cur = conn.execute(stmt)
            applied.append({"statement": stmt, "rowcount": cur.rowcount})
        conn.execute("COMMIT")
    except sqlite3.Error as exc:
        conn.execute("ROLLBACK")
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        conn.close()

    run_pipeline()
    found = run_detection()
    return {"applied": applied, "signals_detected": len(found)}


@app.get("/api/lineage")
def lineage(source: str | None = None) -> dict[str, Any]:
    source_name = source if source and source in all_nodes() else None
    highlight = set(blast_radius(source_name)) if source_name else set()

    nodes = []
    for name in all_nodes():
        layer = node_layer(name)
        status = _table_health(name) if layer != "consumer" else "consumer"
        nodes.append(
            {
                "id": name,
                "layer": layer,
                "status": status,
                "highlighted": name in highlight,
                "is_source": name == source_name,
                "logic": TRANSFORMATION_LOGIC.get(name),
            }
        )

    edges = []
    for src, targets in LINEAGE.items():
        for tgt in targets:
            edges.append(
                {
                    "source": src,
                    "target": tgt,
                    "label": EDGE_TRANSFORMATIONS.get((src, tgt), "data flow"),
                    "hot": src == source_name or src in highlight,
                }
            )

    return {
        "source": source_name,
        "blast_radius": sorted(highlight),
        "nodes": nodes,
        "edges": edges,
        "transformation_logic": TRANSFORMATION_LOGIC,
    }


@app.post("/api/chat")
def chat(req: ChatRequest) -> dict[str, Any]:
    try:
        return chat_once(req.messages)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(
            status_code=503,
            detail=f"LLM call failed: {type(exc).__name__}: {exc}",
        ) from exc
