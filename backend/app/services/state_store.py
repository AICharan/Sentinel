from __future__ import annotations

from copy import deepcopy

APP_STATE = {
    "active_change": None,
    "last_analysis": None,
    "last_fixes": None,
    "latest_test_result": None,
    "pipeline_status": {"healthy": True, "last_run_at": None, "message": "Ready"},
}


def get_state() -> dict:
    return deepcopy(APP_STATE)


def update_state(**kwargs) -> dict:
    APP_STATE.update(kwargs)
    return get_state()
