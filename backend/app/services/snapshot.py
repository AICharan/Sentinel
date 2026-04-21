from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import text

from app.config import ETL_DIR, SNAPSHOT_DIR
from app.db import db_connect, fetch_all


def create_snapshot(triggered_by_change: dict) -> dict:
    snapshot_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    target = SNAPSHOT_DIR / snapshot_id
    target.mkdir(parents=True, exist_ok=True)
    for file_path in ETL_DIR.glob("*.py"):
        shutil.copy2(file_path, target / file_path.name)
    with db_connect() as connection:
        connection.execute(
            text("INSERT INTO snapshots (id, timestamp, triggered_by_change, status) VALUES (:id, :timestamp, :change, :status)"),
            {
                "id": snapshot_id,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "change": json.dumps(triggered_by_change),
                "status": "created",
            },
        )
    return {"id": snapshot_id, "path": str(target)}


def list_snapshots() -> list[dict]:
    return fetch_all("SELECT * FROM snapshots ORDER BY timestamp DESC")


def restore_snapshot(snapshot_id: str) -> dict:
    target = SNAPSHOT_DIR / snapshot_id
    for file_path in target.glob("*.py"):
        shutil.copy2(file_path, ETL_DIR / file_path.name)
    with db_connect() as connection:
        connection.execute(text("UPDATE snapshots SET status = 'restored' WHERE id = :id"), {"id": snapshot_id})
    return {"snapshot_id": snapshot_id, "status": "restored"}
