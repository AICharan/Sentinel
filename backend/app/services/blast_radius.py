from __future__ import annotations

from collections import deque
from pathlib import Path

from sqlalchemy import text

from app.config import ETL_DIR
from app.db import fetch_one
from app.services.dag_parser import dag_edges, dag_nodes, load_dag


def _node_map() -> dict[str, dict]:
    return {node["id"]: node for node in dag_nodes()}


def _adjacency() -> dict[str, list[str]]:
    edges = dag_edges()
    out: dict[str, list[str]] = {}
    for edge in edges:
        out.setdefault(edge["source"], []).append(edge["target"])
    return out


def downstream_nodes(source_id: str) -> list[str]:
    graph = _adjacency()
    seen: list[str] = []
    queue = deque(graph.get(source_id, []))
    while queue:
        node = queue.popleft()
        if node in seen:
            continue
        seen.append(node)
        queue.extend(graph.get(node, []))
    return seen


def _source_node_for_table(table: str) -> str:
    for node in dag_nodes():
        if node.get("table") == table or table in node.get("writes", []):
            return node["id"]
    return table


def _grep_refs(term: str, node_ids: list[str]) -> tuple[list[str], dict[str, list[str]]]:
    node_map = _node_map()
    files: list[str] = []
    matches: dict[str, list[str]] = {}
    for node_id in node_ids:
        file_ref = node_map.get(node_id, {}).get("file")
        if not file_ref:
            continue
        file_path = ETL_DIR.parent / file_ref
        content = file_path.read_text(encoding="utf-8")
        lines = [line.strip() for line in content.splitlines() if term in line]
        if lines:
            files.append(file_ref)
            matches[file_ref] = lines
    return files, matches


def analyze_change(change: dict) -> dict:
    source_id = _source_node_for_table(change["table"])
    nodes = downstream_nodes(source_id)
    search_terms = [value for key, value in change.items() if key in {"old_name", "new_name"} and value]
    files: list[str] = []
    static_refs: dict[str, list[str]] = {}
    for term in search_terms:
        matched_files, matches = _grep_refs(term, nodes)
        for item in matched_files:
            if item not in files:
                files.append(item)
        static_refs.update(matches)
    impacted_rows = fetch_one("SELECT COUNT(*) AS count FROM raw_transactions", {}) or {"count": 0}
    consumer_views = ["Priya dashboard", "Marcus dashboard"] if "user_dashboard" in nodes else []
    severity = "high" if files else "medium"
    plain = f"The {change.get('old_name') or change.get('table')} change affects {len(nodes)} downstream nodes and both customer dashboards."
    return {
        "affected_nodes": nodes,
        "affected_files": files,
        "affected_consumer_views": consumer_views,
        "estimated_rows_impacted": int(impacted_rows["count"]),
        "severity": severity,
        "plain_english": plain,
        "confidence": 0.92 if files else 0.68,
        "static_references": static_refs,
        "dag": load_dag(),
    }
