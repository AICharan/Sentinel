from app.db import fetch_one
from app.seed import seed_all
from app.services.pipeline_runner import run_pipeline


def test_user_spend_profile_references_users():
    seed_all()
    run_pipeline()
    missing = fetch_one(
        """
        SELECT COUNT(*) AS count
        FROM user_spend_profile usp
        LEFT JOIN users u ON u.user_id = usp.user_id
        WHERE u.user_id IS NULL
        """
    )
    assert missing["count"] == 0
