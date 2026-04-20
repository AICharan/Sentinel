"""One-command local restart for Sentinel.

What it does:
1. Stops processes listening on backend/frontend ports.
2. Cleans common caches and transient logs.
3. Starts backend (FastAPI/Uvicorn) and frontend (Vite/React).
4. Performs quick health checks and prints endpoints.

Usage:
  python restart.py
  python restart.py --no-start
  python restart.py --backend-port 8000 --frontend-port 5173
"""
from __future__ import annotations

import argparse
import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import urlopen


ROOT = Path(__file__).resolve().parent
FRONTEND_DIR = ROOT / "frontend"
LOG_DIR = ROOT / "logs"


def _print(msg: str) -> None:
    print(f"[restart] {msg}")


def _best_python() -> str:
    venv_python = ROOT.parent / "venv" / "Scripts" / "python.exe"
    if venv_python.exists():
        return str(venv_python)
    return sys.executable


def _remove_path(path: Path) -> None:
    if not path.exists():
        return
    if path.is_dir():
        shutil.rmtree(path, ignore_errors=True)
    else:
        try:
            path.unlink()
        except OSError:
            pass


def _clean_caches_and_logs() -> None:
    _print("Cleaning caches and transient files...")
    cleanup_dirs = [
        ROOT / "__pycache__",
        ROOT / ".pytest_cache",
        ROOT / ".ruff_cache",
        ROOT / "frontend" / "dist",
        ROOT / "frontend" / "node_modules" / ".vite",
    ]
    for base in [ROOT, ROOT / "agent", ROOT / "simulator", ROOT / "ui", ROOT / "backend", ROOT / "tests"]:
        if base.exists():
            cleanup_dirs.extend(base.rglob("__pycache__"))

    cleanup_files = [
        ROOT / "api.out.log",
        ROOT / "api.err.log",
        ROOT / "streamlit.log",
        ROOT / "streamlit.err.log",
    ]
    cleanup_files.extend(ROOT.glob("*.log"))

    for d in cleanup_dirs:
        _remove_path(Path(d))
    for f in cleanup_files:
        _remove_path(Path(f))

    _print("Cleanup complete.")


def _pids_listening_on_port(port: int) -> set[int]:
    # Windows netstat output parsing.
    cmd = ["netstat", "-ano", "-p", "tcp"]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False, cwd=str(ROOT))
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


def _free_ports(ports: list[int]) -> None:
    for port in ports:
        pids = _pids_listening_on_port(port)
        if not pids:
            _print(f"Port {port} already free.")
            continue
        _print(f"Stopping {len(pids)} process(es) on port {port}: {sorted(pids)}")
        for pid in pids:
            _kill_pid(pid)


def _start_backend(backend_port: int) -> subprocess.Popen:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    out = open(LOG_DIR / "backend.log", "w", encoding="utf-8")
    err = open(LOG_DIR / "backend.err.log", "w", encoding="utf-8")
    cmd = [
        _best_python(),
        "-m",
        "uvicorn",
        "run_api:app",
        "--reload",
        "--host",
        "127.0.0.1",
        "--port",
        str(backend_port),
    ]
    flags = 0
    if os.name == "nt":
        flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS
    _print(f"Starting backend on http://127.0.0.1:{backend_port}")
    return subprocess.Popen(cmd, cwd=str(ROOT), stdout=out, stderr=err, creationflags=flags)


def _start_frontend(frontend_port: int) -> subprocess.Popen:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    out = open(LOG_DIR / "frontend.log", "w", encoding="utf-8")
    err = open(LOG_DIR / "frontend.err.log", "w", encoding="utf-8")
    npm_cmd = "npm.cmd" if os.name == "nt" else "npm"
    cmd = [npm_cmd, "run", "dev", "--", "--host", "127.0.0.1", "--port", str(frontend_port)]
    flags = 0
    if os.name == "nt":
        flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS
    _print(f"Starting frontend on http://127.0.0.1:{frontend_port}")
    return subprocess.Popen(cmd, cwd=str(FRONTEND_DIR), stdout=out, stderr=err, creationflags=flags)


def _backend_health(backend_port: int, timeout_sec: float = 25.0) -> bool:
    deadline = time.time() + timeout_sec
    url = f"http://127.0.0.1:{backend_port}/api/health"
    while time.time() < deadline:
        try:
            with urlopen(url, timeout=2) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            time.sleep(0.8)
    return False


def _tcp_open(port: int, timeout_sec: float = 25.0) -> bool:
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=1.5):
                return True
        except OSError:
            time.sleep(0.8)
    return False


def main() -> int:
    parser = argparse.ArgumentParser(description="Restart Sentinel app stack.")
    parser.add_argument("--backend-port", type=int, default=8000)
    parser.add_argument("--frontend-port", type=int, default=5173)
    parser.add_argument("--no-start", action="store_true", help="Only cleanup/stop ports, do not start services.")
    args = parser.parse_args()

    _print(f"Workspace: {ROOT}")
    _free_ports([args.backend_port, args.frontend_port])
    _clean_caches_and_logs()

    if args.no_start:
        _print("No-start mode complete.")
        return 0

    if not FRONTEND_DIR.exists():
        _print("Frontend directory is missing. Cannot start UI.")
        return 1

    _start_backend(args.backend_port)
    _start_frontend(args.frontend_port)

    backend_ok = _backend_health(args.backend_port)
    frontend_ok = _tcp_open(args.frontend_port)

    base_backend = f"http://127.0.0.1:{args.backend_port}"
    frontend_url = f"http://127.0.0.1:{args.frontend_port}"
    print("")
    _print("Quick access:")
    _print(f"- Frontend:      {frontend_url}")
    _print(f"- API Health:    {base_backend}/api/health")
    _print(f"- LLM Status:    {base_backend}/api/llm-status")
    _print(f"- Swagger UI:    {base_backend}/docs")
    _print(f"- ReDoc:         {base_backend}/redoc")
    _print(f"- OpenAPI JSON:  {base_backend}/openapi.json")
    print("")
    _print(f"Backend status  -> {'OK' if backend_ok else 'NOT READY'}")
    _print(f"Frontend status -> {'OK' if frontend_ok else 'NOT READY'}")
    _print(f"Logs: {LOG_DIR}")
    if not backend_ok or not frontend_ok:
        _print("One or more services are not ready yet. Check logs/backend.err.log and logs/frontend.err.log.")
        return 1
    _print("Sentinel restart complete.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
