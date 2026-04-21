from __future__ import annotations

from collections import Counter

from sqlalchemy import text


def run(connection) -> dict:
    rows = connection.execute(text("SELECT * FROM raw_transactions ORDER BY txn_date, txn_id"))
    items = [dict(row._mapping) for row in rows]
    seen = Counter(row["txn_id"] for row in items)
    connection.execute(text("DELETE FROM cleaned_transactions"))
    for row in items:
        payload = {
            "txn_id": row["txn_id"],
            "user_id": row["user_id"],
            "amount": row["amount"],
            "currency": row["currency"],
            "merchant": row["merchant"],
            "category": row["category"],
            "txn_date": row["txn_date"],
            "is_duplicate": 1 if seen[row["txn_id"]] > 1 else 0,
        }
        connection.execute(
            text(
                """
                INSERT INTO cleaned_transactions
                (txn_id, user_id, amount, currency, merchant, category, txn_date, is_duplicate)
                VALUES (:txn_id, :user_id, :amount, :currency, :merchant, :category, :txn_date, :is_duplicate)
                """
            ),
            payload,
        )
    return {"stage": "clean", "rows_in": len(items), "rows_out": len(items)}
