from __future__ import annotations

import json
import subprocess
from pathlib import Path

from app.config import BACKEND_DIR


def run_pytest() -> dict:
    cmd = ["pytest", "tests", "-q", "--maxfail=1"]
    try:
        completed = subprocess.run(cmd, cwd=BACKEND_DIR, capture_output=True, text=True, timeout=30, check=False)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "summary": "pytest could not run", "details": str(exc), "tests": []}
    stdout = completed.stdout.strip()
    stderr = completed.stderr.strip()
    return {
        "ok": completed.returncode == 0,
        "summary": stdout.splitlines()[-1] if stdout else "no pytest output",
        "details": stderr,
        "tests": stdout.splitlines(),
    }
