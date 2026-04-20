"""Stop Sentinel local app services by freeing known ports.

Usage:
  python stop.py
  python stop.py --backend-port 8000 --frontend-port 5173
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def _print(msg: str) -> None:
    print(f"[stop] {msg}")


def _pids_listening_on_port(port: int) -> set[int]:
    proc = subprocess.run(
        ["netstat", "-ano", "-p", "tcp"],
        capture_output=True,
        text=True,
        check=False,
        cwd=str(ROOT),
    )
    pids: set[int] = set()
    if proc.returncode != 0:
        return pids

    target = f":{port}"
    for line in proc.stdout.splitlines():
        text = line.strip()
        if not text or "LISTENING" not in text:
            continue
        parts = text.split()
        if len(parts) < 5:
            continue
        local_addr = parts[1]
        state = parts[3]
        pid_str = parts[4]
        if target not in local_addr or state != "LISTENING":
            continue
        try:
            pids.add(int(pid_str))
        except ValueError:
            continue
    return pids


def _kill_pid(pid: int) -> None:
    subprocess.run(
        ["taskkill", "/PID", str(pid), "/F"],
        capture_output=True,
        text=True,
        check=False,
        cwd=str(ROOT),
    )


def _stop_port(port: int) -> int:
    pids = _pids_listening_on_port(port)
    if not pids:
        _print(f"Port {port}: already free.")
        return 0
    _print(f"Port {port}: stopping process(es) {sorted(pids)}")
    for pid in pids:
        _kill_pid(pid)
    return len(pids)


def main() -> int:
    parser = argparse.ArgumentParser(description="Stop Sentinel app services.")
    parser.add_argument("--backend-port", type=int, default=8000)
    parser.add_argument("--frontend-port", type=int, default=5173)
    args = parser.parse_args()

    stopped = 0
    stopped += _stop_port(args.backend_port)
    stopped += _stop_port(args.frontend_port)
    _print(f"Done. Processes stopped: {stopped}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

