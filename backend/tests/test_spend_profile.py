from app.db import fetch_all
from app.seed import seed_all
from app.services.pipeline_runner import run_pipeline


def test_user_profiles_have_distinct_category_shapes():
    seed_all()
    run_pipeline()
    priya = fetch_all("SELECT category FROM user_spend_profile WHERE user_id = 'user_001' GROUP BY category ORDER BY SUM(total_usd) DESC")
    marcus = fetch_all("SELECT category FROM user_spend_profile WHERE user_id = 'user_002' GROUP BY category ORDER BY SUM(total_usd) DESC")
    assert priya[0]["category"] in {"Savings", "Investments", "Debt Payment", "Travel"}
    assert marcus[0]["category"] in {"Cash Advance", "Betting", "Late Fee"}
