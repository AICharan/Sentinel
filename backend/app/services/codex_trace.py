from __future__ import annotations

from datetime import datetime, timezone


def trace_event(step: str, title: str, detail: str, status: str = "completed") -> dict:
    return {
        "step": step,
        "title": title,
        "status": status,
        "detail": detail,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
