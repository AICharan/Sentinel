from app.db import fetch_one
from app.seed import seed_all
from app.services.pipeline_runner import run_pipeline


def test_pipeline_populates_derived_tables():
    seed_all()
    run_pipeline()
    cleaned = fetch_one("SELECT COUNT(*) AS count FROM cleaned_transactions")
    enriched = fetch_one("SELECT COUNT(*) AS count FROM enriched_transactions")
    assert cleaned["count"] >= 700
    assert cleaned["count"] == enriched["count"]
