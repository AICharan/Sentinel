from app.db import fetch_all, init_db
from app.seed import seed_all


def test_tables_exist():
    seed_all()
    tables = {row["name"] for row in fetch_all("SELECT name FROM sqlite_master WHERE type='table'")}
    assert "users" in tables
    assert "raw_transactions" in tables
    assert "user_spend_profile" in tables
