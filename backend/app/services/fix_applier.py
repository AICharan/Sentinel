from __future__ import annotations

from pathlib import Path

from app.config import BACKEND_DIR


def apply_file_edits(file_edits: list[dict]) -> list[str]:
    changed: list[str] = []
    for edit in file_edits:
        path = BACKEND_DIR / edit["path"]
        path.write_text(edit["after"], encoding="utf-8")
        changed.append(edit["path"])
    return changed
