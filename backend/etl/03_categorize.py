from __future__ import annotations

from sqlalchemy import text


NORMALIZED = {
    "dining": "Restaurants",
    "transport": "Transport",
    "entertainment": "Entertainment",
    "shopping": "Shopping",
    "groceries": "Groceries",
    "utilities": "Utilities",
    "education": "Education",
    "healthcare": "Healthcare",
    "food": "Food",
}


def run(connection) -> dict:
    rows = connection.execute(text("SELECT txn_id, category FROM enriched_transactions"))
    items = [dict(row._mapping) for row in rows]
    for row in items:
        connection.execute(
            text("UPDATE enriched_transactions SET normalized_category = :normalized WHERE txn_id = :txn_id"),
            {"normalized": NORMALIZED.get(row["category"].strip().lower(), row["category"]), "txn_id": row["txn_id"]},
        )
    return {"stage": "categorize", "rows_in": len(items), "rows_out": len(items)}
