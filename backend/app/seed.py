from __future__ import annotations

import argparse
import random
from datetime import date, timedelta

from sqlalchemy import text

from app.db import db_connect, init_db

USER_FIXTURES = [
    {
        "user_id": "user_001",
        "name": "Priya Sharma",
        "email": "priya@example.com",
        "home_currency": "USD",
        "categories": ["Dining", "Transport", "Travel", "Savings", "Investments", "Debt Payment"],
        "mix": [0.18, 0.16, 0.12, 0.22, 0.18, 0.14],
        "currencies": ["USD", "EUR", "GBP"],
        "currency_mix": [0.72, 0.2, 0.08],
        "count": 300,
    },
    {
        "user_id": "user_002",
        "name": "Marcus Chen",
        "email": "marcus@example.com",
        "home_currency": "USD",
        "categories": ["Groceries", "Utilities", "Healthcare", "Late Fee", "Cash Advance", "Betting"],
        "mix": [0.2, 0.16, 0.12, 0.18, 0.18, 0.16],
        "currencies": ["USD", "EUR", "GBP"],
        "currency_mix": [0.9, 0.06, 0.04],
        "count": 400,
    },
]

MERCHANTS = {
    "Dining": ["Noodle Nest", "Golden Wok", "Urban Fork", "Cedar Grill", "Luna Sushi", "Harvest Bowl", "Tap House", "Saffron Table"],
    "Transport": ["MetroCab", "RideQuick", "CityRail", "ParkEasy", "SkyShuttle", "RouteGo", "SwiftBike", "FuelUp"],
    "Entertainment": ["Cinehouse", "Melody Arena", "Pixel Arcade", "StreamFlix", "StageLight", "FunZone", "PlayPass", "Evently"],
    "Shopping": ["North Mall", "Thread & Co", "HomeFoundry", "Daily Goods", "Market Lane", "StyleCart", "Prime Picks", "Loft Living"],
    "Travel": ["Skyward Air", "Harbor Hotel", "Orbit Rail", "Waypoint Tours", "Summit Stay", "Vista Trip", "Coastal Escape", "Flyline"],
    "Savings": ["Rainy Day Vault", "Future Fund", "Goal Keeper", "SecureNest", "Reserve Pocket", "Northstar Save", "Flex Cushion", "Safe Harbor"],
    "Investments": ["BluePeak Invest", "NorthStar Brokerage", "Evergreen Capital", "Index Pilot", "Horizon Wealth", "Summit ETF", "BrightPath Invest", "Orbit Portfolio"],
    "Debt Payment": ["Student Loan Servicing", "Credit Card Paydown", "Auto Loan Bank", "Mortgage Hub", "Refi Direct", "Balance Zero", "Loan Clear", "Principal First"],
    "Groceries": ["Fresh Basket", "Green Cart", "Family Mart", "Local Harvest", "Corner Pantry", "Daily Market", "Value Foods", "Whole Pantry"],
    "Utilities": ["WaterGrid", "PowerBeam", "FiberFast", "HeatWorks", "City Gas", "BrightNet", "AquaFlow", "Utility Hub"],
    "Education": ["Bright Minds", "Tutor Loop", "SkillFoundry", "Code Corner", "LearnWell", "Campus Store", "Study Spark", "EduPlus"],
    "Healthcare": ["HealthFirst", "MediPoint", "Smile Dental", "CareLab", "Vision Center", "Well Clinic", "Pharma Hub", "Active Physio"],
    "Late Fee": ["Metro Credit Late Fee", "Utility Penalty Desk", "Card Services Fee", "Lease Penalty", "Collections Notice", "Payment Retry Fee", "Bank Overlimit", "Missed Due Date"],
    "Cash Advance": ["QuickCash Kiosk", "FastFunds ATM", "Bridge Loan Point", "RushCash Advance", "Pocket Credit", "Express Advance", "CashNow Line", "Rapid Relief"],
    "Betting": ["Lucky Lines", "Night Owl Bets", "Flash Odds", "Stadium Picks", "QuickSpin", "Parlay House", "Ace Wager", "GameDay Cash"],
}

AMOUNTS = {
    "Dining": (12, 85),
    "Transport": (6, 55),
    "Entertainment": (14, 130),
    "Shopping": (18, 240),
    "Travel": (80, 420),
    "Savings": (120, 500),
    "Investments": (150, 650),
    "Debt Payment": (90, 540),
    "Groceries": (22, 180),
    "Utilities": (45, 220),
    "Education": (30, 260),
    "Healthcare": (25, 310),
    "Late Fee": (25, 85),
    "Cash Advance": (90, 420),
    "Betting": (40, 260),
}

FX_RATES = {"USD": 1.0, "EUR": 1.08, "GBP": 1.25, "JPY": 0.0067, "INR": 0.012}


def reset_database() -> None:
    init_db()
    with db_connect() as connection:
        for table in [
            "agent_runs",
            "snapshots",
            "monthly_summary",
            "user_spend_profile",
            "enriched_transactions",
            "cleaned_transactions",
            "raw_transactions",
            "fx_rates",
            "users",
        ]:
            connection.execute(text(f"DELETE FROM {table}"))


def seed_all() -> None:
    random.seed(7)
    reset_database()
    today = date.today()
    start_date = today - timedelta(days=180)
    with db_connect() as connection:
        for user in USER_FIXTURES:
            connection.execute(text(
                "INSERT INTO users (user_id, name, email, home_currency) VALUES (:user_id, :name, :email, :home_currency)"
            ), user)
            for idx in range(user["count"]):
                category = random.choices(user["categories"], weights=user["mix"], k=1)[0]
                amount = round(random.uniform(*AMOUNTS[category]), 2)
                currency = random.choices(user["currencies"], weights=user["currency_mix"], k=1)[0]
                merchant = random.choice(MERCHANTS[category])
                txn_date = start_date + timedelta(days=random.randint(0, 179))
                record = {
                    "txn_id": f"{user['user_id']}_txn_{idx + 1:03d}",
                    "user_id": user["user_id"],
                    "amount": amount,
                    "currency": currency,
                    "merchant": merchant,
                    "category": category,
                    "txn_date": txn_date.isoformat(),
                }
                connection.execute(text(
                    """
                    INSERT INTO raw_transactions
                    (txn_id, user_id, amount, currency, merchant, category, txn_date)
                    VALUES (:txn_id, :user_id, :amount, :currency, :merchant, :category, :txn_date)
                    """
                ), record)
        for currency, rate in FX_RATES.items():
            connection.execute(text(
                "INSERT INTO fx_rates (currency, rate_to_usd, effective_date) VALUES (:currency, :rate_to_usd, :effective_date)"
            ), {"currency": currency, "rate_to_usd": rate, "effective_date": today.isoformat()})


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--reset", action="store_true")
    parser.parse_args()
    seed_all()


if __name__ == "__main__":
    main()
