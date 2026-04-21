from __future__ import annotations

from pathlib import Path

import yaml

from app.config import DAG_PATH


def load_dag(path: Path | None = None) -> dict:
    target = path or DAG_PATH
    return yaml.safe_load(target.read_text(encoding="utf-8"))


def dag_nodes() -> list[dict]:
    return load_dag()["nodes"]


def dag_edges() -> list[dict]:
    edges: list[dict] = []
    producers: dict[str, str] = {}
    for node in dag_nodes():
        for table in node.get("writes", []):
            producers[table] = node["id"]
        if node.get("table"):
            producers[node["table"]] = node["id"]
    for node in dag_nodes():
        for read in node.get("reads", []):
            source = producers.get(read, read)
            edges.append({"source": source, "target": node["id"], "label": read})
    return edges
