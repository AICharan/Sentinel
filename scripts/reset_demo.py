from __future__ import annotations

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
DB_PATH = BACKEND / "banking.db"
SNAPSHOTS = BACKEND / "snapshots"


def main() -> None:
    if DB_PATH.exists():
        DB_PATH.unlink()
    if SNAPSHOTS.exists():
        for path in SNAPSHOTS.iterdir():
            if path.name == ".gitkeep":
                continue
            if path.is_dir():
                shutil.rmtree(path)
            else:
                path.unlink()


if __name__ == "__main__":
    main()
