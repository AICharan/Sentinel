from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.db import fetch_all, fetch_one

router = APIRouter(prefix="/api", tags=["banking"])

USER_MAP = {"1": "user_001", "2": "user_002", "user_001": "user_001", "user_002": "user_002"}


def _resolve_user(user_id: str) -> str:
    resolved = USER_MAP.get(user_id, user_id)
    if not fetch_one("SELECT user_id FROM users WHERE user_id = :user_id", {"user_id": resolved}):
        raise HTTPException(status_code=404, detail="User not found")
    return resolved


@router.get("/users")
def users() -> list[dict]:
    return fetch_all("SELECT user_id, name, email, home_currency FROM users ORDER BY user_id")


@router.get("/users/{user_id}/summary")
def user_summary(user_id: str) -> dict:
    resolved = _resolve_user(user_id)
    user = fetch_one("SELECT user_id, name, home_currency FROM users WHERE user_id = :user_id", {"user_id": resolved})
    current_month = fetch_one(
        """
        SELECT month, total_spend_usd
        FROM monthly_summary
        WHERE user_id = :user_id
        ORDER BY month DESC
        LIMIT 1
        """,
        {"user_id": resolved},
    ) or {"month": None, "total_spend_usd": 0}
    top_category = fetch_one(
        """
        SELECT category, total_usd
        FROM user_spend_profile
        WHERE user_id = :user_id
        ORDER BY total_usd DESC
        LIMIT 1
        """,
        {"user_id": resolved},
    ) or {"category": "N/A", "total_usd": 0}
    posture = fetch_one(
        """
        SELECT
          SUM(CASE WHEN category IN ('Savings', 'Investments', 'Debt Payment', 'Travel') THEN total_usd ELSE 0 END) AS positive_total,
          SUM(CASE WHEN category IN ('Late Fee', 'Cash Advance', 'Betting') THEN total_usd ELSE 0 END) AS risk_total,
          SUM(total_usd) AS overall_total
        FROM user_spend_profile
        WHERE user_id = :user_id
        """,
        {"user_id": resolved},
    ) or {"positive_total": 0, "risk_total": 0, "overall_total": 0}
    positive_total = float(posture["positive_total"] or 0)
    risk_total = float(posture["risk_total"] or 0)
    overall_total = float(posture["overall_total"] or 0)
    outlook = {
        "label": "Resilient",
        "tone": "positive",
        "headline": "High savings discipline and proactive debt reduction",
    }
    if risk_total > positive_total:
        outlook = {
            "label": "Strained",
            "tone": "negative",
            "headline": "High fee pressure and high-risk cash behavior",
        }
    return {
        "user": user,
        "current_month": current_month,
        "top_category": top_category,
        "financial_outlook": outlook,
        "posture_metrics": {
            "positive_total": round(positive_total, 2),
            "risk_total": round(risk_total, 2),
            "overall_total": round(overall_total, 2),
        },
    }


@router.get("/users/{user_id}/transactions")
def user_transactions(user_id: str) -> list[dict]:
    resolved = _resolve_user(user_id)
    return fetch_all(
        """
        SELECT txn_id, merchant, category, currency, amount, amount_usd, txn_date
        FROM enriched_transactions
        WHERE user_id = :user_id
        ORDER BY txn_date DESC, txn_id DESC
        LIMIT 40
        """,
        {"user_id": resolved},
    )


@router.get("/users/{user_id}/spend-profile")
def spend_profile(user_id: str) -> dict:
    resolved = _resolve_user(user_id)
    by_category = fetch_all(
        """
        SELECT category, SUM(total_usd) AS total_usd, SUM(txn_count) AS txn_count
        FROM user_spend_profile
        WHERE user_id = :user_id
        GROUP BY category
        ORDER BY total_usd DESC
        """,
        {"user_id": resolved},
    )
    monthly = fetch_all(
        """
        SELECT month, total_spend_usd
        FROM monthly_summary
        WHERE user_id = :user_id
        ORDER BY month
        """,
        {"user_id": resolved},
    )
    return {"categories": by_category, "monthly": monthly}
