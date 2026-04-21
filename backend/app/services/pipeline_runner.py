from __future__ import annotations

import importlib.util
from pathlib import Path

from sqlalchemy import text

from app.config import ETL_DIR
from app.db import db_connect, init_db

ETL_FILES = [
    "01_clean_transactions.py",
    "02_fx_convert.py",
    "03_categorize.py",
    "04_spend_profile.py",
]


def _load_module(path: Path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


def run_pipeline() -> dict:
    init_db()
    results: list[dict] = []
    with db_connect() as connection:
        for name in ETL_FILES:
            module = _load_module(ETL_DIR / name)
            results.append(module.run(connection))
        row = connection.execute(text("SELECT MAX(txn_date) AS last_txn_date FROM raw_transactions")).first()
        last_run_at = row._mapping["last_txn_date"] if row else None
    return {"status": "healthy", "last_run_at": last_run_at, "stages": results}


if __name__ == "__main__":
    run_pipeline()
