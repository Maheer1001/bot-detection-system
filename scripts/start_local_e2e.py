#!/usr/bin/env python3
"""Start the 4 local services for end-to-end testing with ai-data-collection.

Services started:
  1. Origin app (ai-data-collection/app) on http://127.0.0.1:8081
  2. Backend + Captcha + ML models       on http://localhost:5001
  3. Sauron WebSocket server             on ws://localhost:26141
  4. Website Guard reverse proxy         on http://localhost:8080
"""

import argparse
import os
import secrets
import signal
import subprocess
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env")
DEFAULT_ORIGIN_DIR = os.getenv("E2E_ORIGIN_DIR") or None


def pick_python() -> str:
    venv_py = PROJECT_ROOT / "backend" / ".venv" / "bin" / "python"
    return str(venv_py) if venv_py.is_file() else sys.executable


def main() -> None:
    parser = argparse.ArgumentParser(description="Run local BotBuster E2E stack")
    parser.add_argument(
        "--origin-dir",
        type=Path,
        default=Path(DEFAULT_ORIGIN_DIR) if DEFAULT_ORIGIN_DIR else None,
        required=DEFAULT_ORIGIN_DIR is None,
        help="Static directory to serve behind website_guard on :8081 (or set E2E_ORIGIN_DIR)",
    )
    parser.add_argument(
        "--events-per-score",
        type=int,
        default=48,
        help="Events between ws_sauron /classify calls (default: 48 for faster local feedback)",
    )
    args = parser.parse_args()

    if not args.origin_dir.is_dir():
        raise SystemExit(f"Origin directory not found: {args.origin_dir}")

    py = pick_python()
    base_env = os.environ.copy()
    base_env.setdefault("GUARD_SESSION_SECRET", secrets.token_urlsafe(32))
    base_env.setdefault("CAPTCHA_COOKIE_SECRET", secrets.token_urlsafe(32))
    base_env["RETURN_URL"] = "http://localhost:8080/index.html"
    base_env["SCANNER_WS_URL"] = "ws://localhost:26141"
    base_env["SCANNER_SOURCE"] = "test_guard"
    base_env["API_BASE"] = "http://127.0.0.1:5001"
    base_env["LISTEN_PORT"] = "26141"
    base_env["EVENTS_PER_SCORE"] = str(args.events_per_score)
    base_env["GUARD_CONFIG"] = "config.local.json"
    base_env["PYTHONUNBUFFERED"] = "1"

    specs = [
        (
            "origin",
            [py, "-m", "http.server", "8081", "--bind", "127.0.0.1", "--protocol", "HTTP/1.1", "--directory", str(args.origin_dir)],
            PROJECT_ROOT,
        ),
        (
            "backend",
            [py, "-m", "flask", "--app", "app", "run", "--host", "127.0.0.1", "--port", "5001", "--no-reload"],
            PROJECT_ROOT / "backend",
        ),
        (
            "ws_sauron",
            [py, "ws_sauron.py"],
            PROJECT_ROOT / "sauron",
        ),
        (
            "website_guard",
            [py, "src/__main__.py"],
            PROJECT_ROOT / "website_guard",
        ),
    ]

    procs: list[tuple[str, subprocess.Popen]] = []

    def shutdown(*_args: object) -> None:
        print("\nStopping local E2E stack...")
        for name, proc in reversed(procs):
            if proc.poll() is None:
                proc.terminate()
        deadline = time.time() + 5
        for _name, proc in procs:
            remaining = max(0.0, deadline - time.time())
            try:
                proc.wait(timeout=remaining)
            except subprocess.TimeoutExpired:
                proc.kill()
        raise SystemExit(0)

    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    for name, cmd, cwd in specs:
        print(f"[start] {name}: {' '.join(cmd)} (cwd={cwd})")
        proc = subprocess.Popen(cmd, cwd=str(cwd), env=base_env)
        procs.append((name, proc))
        if name == "backend":
            time.sleep(2.5)
        else:
            time.sleep(0.4)

    print("\nLocal E2E stack is running:")
    print("  Guarded app (open this): http://localhost:8080/index.html")
    print("  Origin app:              http://127.0.0.1:8081/index.html")
    print("  Backend & Captcha:       http://localhost:5001/")
    print("  Sauron WebSocket:        ws://localhost:26141")
    print("Press Ctrl+C to stop all services.\n")

    while True:
        for name, proc in procs:
            code = proc.poll()
            if code is not None:
                print(f"[exit] {name} exited unexpectedly with code {code}")
                shutdown()
        time.sleep(0.5)


if __name__ == "__main__":
    main()
