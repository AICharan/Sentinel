"""Simple git helper for add/commit/push with required commit message.

Usage:
  python gitpush.py "your commit message"
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def run_cmd(cmd: list[str]) -> None:
    print(f"[gitpush] running: {' '.join(cmd)}")
    result = subprocess.run(cmd, cwd=ROOT, check=False)
    if result.returncode != 0:
        print(f"[gitpush] failed with exit code {result.returncode}")
        raise SystemExit(result.returncode)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run git add/commit/push with a required message.")
    parser.add_argument("message", help="Commit message (required).")
    args = parser.parse_args()

    message = (args.message or "").strip()
    if not message:
        print("[gitpush] commit message is required and cannot be empty.")
        return 2

    run_cmd(["git", "add", "."])
    run_cmd(["git", "commit", "-m", message])
    run_cmd(["git", "push"])
    print("[gitpush] done.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

