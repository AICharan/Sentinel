from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from mcp.server.fastmcp import FastMCP

from app.db import fetch_all
from app.services.blast_radius import analyze_change
from app.services.dag_parser import dag_edges, dag_nodes
from app.services.snapshot import list_snapshots, restore_snapshot
from app.services.test_runner import run_pytest

mcp = FastMCP("etl-copilot")


@mcp.tool()
def get_pipeline_graph() -> dict:
    return {"nodes": dag_nodes(), "edges": dag_edges()}


@mcp.tool()
def get_source_schema() -> dict:
    tables = ["raw_transactions", "fx_rates", "cleaned_transactions", "enriched_transactions"]
    return {table: fetch_all(f"PRAGMA table_info({table})") for table in tables}


@mcp.tool()
def analyze_static_blast_radius(change_json: str) -> dict:
    return analyze_change(json.loads(change_json))


@mcp.tool()
def run_pipeline_tests() -> dict:
    return run_pytest()


@mcp.tool()
def list_snapshot_records() -> list[dict]:
    return list_snapshots()


@mcp.tool()
def rollback_snapshot(snapshot_id: str) -> dict:
    return restore_snapshot(snapshot_id)


if __name__ == "__main__":
    mcp.run()
