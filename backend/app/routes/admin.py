from __future__ import annotations

import json

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import text

from app.db import db_connect, fetch_all, fetch_one
from app.routes.ai import analyze_change_payload
from app.services.codex_trace import trace_event
from app.services.dag_parser import dag_edges, dag_nodes
from app.services.snapshot import list_snapshots
from app.services.source_mutation import apply_change_to_source
from app.services.state_store import get_state, update_state

router = APIRouter(prefix="/api/admin", tags=["admin"])


class InjectChangeRequest(BaseModel):
    change: dict


@router.get("/graph")
def graph() -> dict:
    state = get_state()
    impacted = set((state.get("last_analysis") or {}).get("affected_nodes", []))
    nodes = []
    for node in dag_nodes():
        node_type = node["type"]
        status = "impacted" if node["id"] in impacted else "healthy"
        if node_type == "consumer":
            status = "consumer"
        nodes.append({"id": node["id"], "type": node_type, "status": status, **node})
    return {"nodes": nodes, "edges": dag_edges()}


@router.get("/pipeline-status")
def pipeline_status() -> dict:
    state = get_state()
    row = fetch_one("SELECT MAX(timestamp) AS timestamp FROM agent_runs")
    return {
        **state["pipeline_status"],
        "last_agent_run_at": None if not row else row["timestamp"],
        "active_change": state["active_change"],
    }


@router.post("/inject-change")
def inject_change(request: InjectChangeRequest) -> dict:
    change = request.change
    trace = [
        trace_event("parse_source_change", "Received source change", f"{change['change_type']} on {change['table']}"),
        trace_event("mutate_source", "Applied source mutation", "Changed the upstream schema transactionally"),
    ]
    mutation = apply_change_to_source(change)
    analysis = analyze_change_payload(change)
    trace.extend(analysis["trace"])
    update_state(
        active_change=change,
        last_analysis=analysis,
        pipeline_status={"healthy": False, "last_run_at": mutation["timestamp"], "message": "Change injected, remediation required"},
    )
    return {"change": change, "analysis": analysis, "trace": trace}


@router.get("/snapshots")
def snapshots() -> list[dict]:
    return list_snapshots()


@router.get("/agent-runs/latest")
def latest_agent_run() -> dict:
    row = fetch_one("SELECT * FROM agent_runs ORDER BY timestamp DESC LIMIT 1")
    if not row:
        return {"item": None}
    return {
        "item": {
            **row,
            "change_json": json.loads(row["change_json"]),
            "trace_json": json.loads(row["trace_json"]),
        }
    }
