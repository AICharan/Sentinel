from __future__ import annotations

from collections import defaultdict

from sqlalchemy import text


def run(connection) -> dict:
    rows = connection.execute(text("SELECT * FROM enriched_transactions ORDER BY txn_date"))
    items = [dict(row._mapping) for row in rows]
    category_rollup = defaultdict(lambda: {"total_usd": 0.0, "txn_count": 0})
    monthly_rollup = defaultdict(float)
    for row in items:
        month = row["txn_date"][:7]
        category_key = (row["user_id"], row["normalized_category"], month)
        monthly_key = (row["user_id"], month)
        category_rollup[category_key]["total_usd"] += row["amount_usd"]
        category_rollup[category_key]["txn_count"] += 1
        monthly_rollup[monthly_key] += row["amount_usd"]
    connection.execute(text("DELETE FROM user_spend_profile"))
    connection.execute(text("DELETE FROM monthly_summary"))
    for (user_id, category, month), values in category_rollup.items():
        connection.execute(
            text("INSERT INTO user_spend_profile (user_id, category, month, total_usd, txn_count) VALUES (:user_id, :category, :month, :total_usd, :txn_count)"),
            {"user_id": user_id, "category": category, "month": month, "total_usd": round(values["total_usd"], 2), "txn_count": values["txn_count"]},
        )
    for (user_id, month), total in monthly_rollup.items():
        connection.execute(
            text("INSERT INTO monthly_summary (user_id, month, total_spend_usd) VALUES (:user_id, :month, :total_spend_usd)"),
            {"user_id": user_id, "month": month, "total_spend_usd": round(total, 2)},
        )
    return {"stage": "spend_profile", "rows_in": len(items), "rows_out": len(category_rollup)}
