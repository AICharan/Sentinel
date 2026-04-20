"""Smoke tests: schema, ETL, bug injection, detector, and tool dispatch."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


@pytest.fixture(scope="module", autouse=True)
def _seed_db(tmp_path_factory):
    # Use a test DB in a temp dir so we don't disturb the demo data.
    tmp_dir = tmp_path_factory.mktemp("sentinel_test")
    db_path = tmp_dir / "sentinel.db"
    os.environ["SENTINEL_TEST_DB"] = str(db_path)
    from config import DATA_DIR  # noqa: F401
    import config

    config.DB_PATH = db_path

    from simulator import schema as schema_mod
    schema_mod.DB_PATH = db_path
    from simulator import seed as seed_mod
    seed_mod.DB_PATH = db_path

    from simulator.schema import create_all
    from simulator.seed import seed_all

    # Shrink the seed for speed
    import config as cfg
    cfg.N_CUSTOMERS = 200
    cfg.N_ACCOUNTS = 300
    cfg.N_MERCHANTS = 40
    cfg.N_TRANSACTIONS = 2_000
    cfg.DAYS_OF_HISTORY = 7

    create_all(db_path)
    seed_all(db_path)
    yield


def test_etl_runs():
    from simulator.etl import run_pipeline

    result = run_pipeline()
    assert result["staging"]["rows_out"] > 0
    assert result["mart"]["rows_out"] > 0


def test_bug_and_detector():
    from agent.detector import run_detection
    from simulator.bugs import inject_currency_flip, reset_bugs
    from simulator.etl import run_pipeline

    inject_currency_flip()
    run_pipeline()
    signals = run_detection()
    assert any(s.severity in {"MEDIUM", "HIGH"} for s in signals)
    reset_bugs()
    run_pipeline()


def test_tool_dispatch_read_only():
    from agent.tools import dispatch

    # Read allowed.
    r = dispatch("query_table", {"sql": "SELECT 1 AS one"})
    assert "rows" in r

    # Write rejected.
    r = dispatch("query_table", {"sql": "DELETE FROM raw_transactions"})
    assert "error" in r


def test_lineage_helpers():
    from agent.lineage import blast_radius, downstream, upstream

    assert "fact_transactions" in blast_radius("raw_transactions")
    assert "stg_transactions" in downstream("raw_transactions")
    assert "stg_transactions" in upstream("fact_transactions")
