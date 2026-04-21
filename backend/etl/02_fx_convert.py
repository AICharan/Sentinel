from __future__ import annotations

from sqlalchemy import text


def run(connection) -> dict:
    rates = {
        row._mapping["currency"]: row._mapping["rate_to_usd"]
        for row in connection.execute(text("SELECT currency, rate_to_usd FROM fx_rates"))
    }
    rows = connection.execute(text("SELECT * FROM cleaned_transactions ORDER BY txn_date, txn_id"))
    items = [dict(row._mapping) for row in rows]
    connection.execute(text("DELETE FROM enriched_transactions"))
    for row in items:
        payload = {
            "txn_id": row["txn_id"],
            "user_id": row["user_id"],
            "amount": row["amount"],
            "currency": row["currency"],
            "amount_usd": round(row["amount"] * rates[row["currency"]], 2),
            "merchant": row["merchant"],
            "category": row["category"],
            "normalized_category": row["category"].strip().lower(),
            "txn_date": row["txn_date"],
        }
        connection.execute(
            text(
                """
                INSERT INTO enriched_transactions
                (txn_id, user_id, amount, currency, amount_usd, merchant, category, normalized_category, txn_date)
                VALUES (:txn_id, :user_id, :amount, :currency, :amount_usd, :merchant, :category, :normalized_category, :txn_date)
                """
            ),
            payload,
        )
    return {"stage": "fx_convert", "rows_in": len(items), "rows_out": len(items)}
