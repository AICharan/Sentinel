"""Seed Sentinel's SQLite database with realistic synthetic banking data."""
from __future__ import annotations

import json
import random
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterable

import numpy as np
from faker import Faker

from config import (
    CURRENCY_MIX,
    DAYS_OF_HISTORY,
    DB_PATH,
    N_ACCOUNTS,
    N_CUSTOMERS,
    N_MERCHANTS,
    N_TRANSACTIONS,
)
from simulator.schema import ALL_TABLES, create_all, get_connection

fake = Faker()
Faker.seed(42)
random.seed(42)
np.random.seed(42)

MCC_CATEGORIES = [
    ("5411", "Grocery", 0.22),
    ("5812", "Dining", 0.18),
    ("5541", "Fuel", 0.08),
    ("4511", "Travel", 0.06),
    ("5999", "Retail", 0.15),
    ("7011", "Lodging", 0.04),
    ("4121", "Rideshare", 0.07),
    ("5311", "Department Store", 0.05),
    ("5912", "Pharmacy", 0.05),
    ("6011", "ATM / Cash", 0.05),
    ("5944", "Jewelry", 0.02),
    ("7999", "Entertainment", 0.03),
]

SEGMENTS = [("retail", 0.75), ("sme", 0.20), ("corporate", 0.05)]
COUNTRIES = ["US", "GB", "DE", "FR", "ES", "IT", "NL", "IE"]
ACCOUNT_TYPES = ["checking", "savings", "credit", "business"]
TXN_TYPES = ["purchase", "refund", "transfer", "withdrawal", "deposit"]

BASE_FX = {"USD/USD": 1.0, "EUR/USD": 1.08, "GBP/USD": 1.27}


def _weighted_choice(pairs):
    values, weights = zip(*[(v, w) for v, *_, w in pairs] if len(pairs[0]) == 3 else pairs)
    return random.choices(values, weights=weights, k=1)[0]


def _pick_segment() -> str:
    values, weights = zip(*SEGMENTS)
    return random.choices(values, weights=weights, k=1)[0]


def _pick_currency() -> str:
    values, weights = zip(*CURRENCY_MIX.items())
    return random.choices(values, weights=weights, k=1)[0]


def _pick_mcc():
    values = [(code, cat) for code, cat, _ in MCC_CATEGORIES]
    weights = [w for _, _, w in MCC_CATEGORIES]
    return random.choices(values, weights=weights, k=1)[0]


def _random_amount() -> float:
    # log-normal with mean ~$80, occasional tail
    base = float(np.random.lognormal(mean=4.0, sigma=1.0))
    if random.random() < 0.02:
        base *= random.uniform(50, 200)  # high-value tail
    return round(max(1.0, base), 2)


def _generate_customers(n: int):
    for i in range(n):
        yield (
            f"C{i:07d}",
            fake.name(),
            random.choice(COUNTRIES),
            _pick_segment(),
            random.choices(["verified", "pending", "rejected"], weights=[0.9, 0.08, 0.02])[0],
        )


def _generate_accounts(customer_ids, n: int):
    for i in range(n):
        cust = random.choice(customer_ids)
        opened = fake.date_between(start_date="-5y", end_date="-30d").isoformat()
        yield (
            f"A{i:07d}",
            cust,
            random.choice(ACCOUNT_TYPES),
            opened,
            random.choices(["active", "dormant", "closed"], weights=[0.92, 0.05, 0.03])[0],
        )


def _generate_merchants(n: int):
    for i in range(n):
        code, category = _pick_mcc()
        yield (
            f"M{i:05d}",
            fake.company(),
            code,
            category,
        )


def _generate_fx_rates():
    now = datetime.now(timezone.utc).isoformat()
    return [(pair, rate, now) for pair, rate in BASE_FX.items()]


def _generate_transactions(account_ids, merchant_ids, n: int):
    start = datetime.now(timezone.utc) - timedelta(days=DAYS_OF_HISTORY)
    for i in range(n):
        ts = start + timedelta(seconds=int(random.random() * DAYS_OF_HISTORY * 86_400))
        account = random.choice(account_ids)
        merchant = random.choice(merchant_ids)
        currency = _pick_currency()
        amount = _random_amount()
        payload = {"channel": random.choice(["pos", "online", "atm", "mobile"])}
        yield (
            f"T{i:09d}",
            account,
            amount,
            currency,
            ts.isoformat(),
            merchant,
            random.choices(TXN_TYPES, weights=[0.82, 0.05, 0.06, 0.04, 0.03])[0],
            json.dumps(payload),
        )


def _bulk_insert(conn: sqlite3.Connection, table: str, rows: Iterable[tuple], columns: int):
    placeholders = ",".join(["?"] * columns)
    conn.executemany(f"INSERT OR REPLACE INTO {table} VALUES ({placeholders})", rows)


def wipe_database(db_path: Path = DB_PATH) -> None:
    conn = get_connection(db_path)
    try:
        for tbl in ALL_TABLES + [
            "etl_runs", "signals", "change_log", "table_snapshots",
            "active_bugs", "investigation_log", "raw_transactions_quarantine",
        ]:
            conn.execute(f"DELETE FROM {tbl}")
    finally:
        conn.close()


def seed_all(db_path: Path = DB_PATH, verbose: bool = False) -> dict:
    """Wipe and repopulate the raw layer with synthetic banking data."""
    create_all(db_path)
    wipe_database(db_path)
    conn = get_connection(db_path)
    try:
        conn.execute("BEGIN")

        customers = list(_generate_customers(N_CUSTOMERS))
        _bulk_insert(conn, "raw_customers", customers, 5)

        customer_ids = [c[0] for c in customers]
        accounts = list(_generate_accounts(customer_ids, N_ACCOUNTS))
        _bulk_insert(conn, "raw_accounts", accounts, 5)

        merchants = list(_generate_merchants(N_MERCHANTS))
        _bulk_insert(conn, "raw_merchants", merchants, 4)

        fx = _generate_fx_rates()
        _bulk_insert(conn, "raw_fx_rates", fx, 3)

        account_ids = [a[0] for a in accounts]
        merchant_ids = [m[0] for m in merchants]

        # stream transactions in chunks for memory efficiency
        batch: list[tuple] = []
        total = 0
        for row in _generate_transactions(account_ids, merchant_ids, N_TRANSACTIONS):
            batch.append(row)
            if len(batch) >= 20_000:
                _bulk_insert(conn, "raw_transactions", batch, 8)
                total += len(batch)
                batch = []
        if batch:
            _bulk_insert(conn, "raw_transactions", batch, 8)
            total += len(batch)

        conn.execute("COMMIT")

        if verbose:
            print(f"Seeded {N_CUSTOMERS} customers, {N_ACCOUNTS} accounts, "
                  f"{N_MERCHANTS} merchants, {total} transactions")

        return {
            "customers": N_CUSTOMERS,
            "accounts": N_ACCOUNTS,
            "merchants": N_MERCHANTS,
            "transactions": total,
            "fx_rates": len(fx),
        }
    finally:
        conn.close()


if __name__ == "__main__":
    stats = seed_all(verbose=True)
    print(stats)
