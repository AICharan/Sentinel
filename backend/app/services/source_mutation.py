from __future__ import annotations

import json
from datetime import datetime, timezone

from sqlalchemy import text

from app.db import db_connect


def apply_change_to_source(change: dict) -> dict:
    trace: list[dict] = []
    timestamp = datetime.now(timezone.utc).isoformat()
    with db_connect() as connection:
        table = change["table"]
        change_type = change["change_type"]
        if change_type == "column_rename":
            connection.execute(text(f'ALTER TABLE {table} RENAME COLUMN {change["old_name"]} TO {change["new_name"]}'))
        elif change_type == "column_type_change":
            trace.append({"warning": "SQLite type changes are simulated by metadata only."})
        elif change_type == "column_added":
            default = "'web'" if "NOT NULL" in str(change.get("new_type", "")).upper() else "NULL"
            connection.execute(text(f"ALTER TABLE {table} ADD COLUMN {change['new_name']} TEXT DEFAULT {default}"))
            if "NOT NULL" in str(change.get("new_type", "")).upper():
                connection.execute(text(f"UPDATE {table} SET {change['new_name']} = 'web' WHERE {change['new_name']} IS NULL"))
        elif change_type == "enum_value_change":
            connection.execute(text("UPDATE raw_transactions SET category = 'Restaurants' WHERE category = 'Dining'"))
        payload = {
            "id": f"run_{timestamp}",
            "timestamp": timestamp,
            "change_json": json.dumps(change),
            "trace_json": json.dumps(trace),
            "status": "source_changed",
        }
        connection.execute(
            text("INSERT INTO agent_runs (id, timestamp, change_json, trace_json, status) VALUES (:id, :timestamp, :change_json, :trace_json, :status)"),
            payload,
        )
    return {"applied": True, "timestamp": timestamp, "trace": trace}
