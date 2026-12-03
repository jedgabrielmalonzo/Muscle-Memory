"""Single-instance local launcher and threaded WSGI server for Muscle Memory."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

import httpx
from werkzeug.serving import make_server

from app.server import create_app
from app.startup_win import find_app_browser

PROJECT_ROOT = Path(__file__).resolve().parent


def _ensure_safe_stdio() -> None:
    """Redirect None stdout/stderr when launched via pythonw.exe on Windows."""
    if sys.stdout is None or sys.stderr is None:
        log_dir = PROJECT_ROOT / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        log_file = open(log_dir / "server.log", "a", encoding="utf-8", buffering=1)
        if sys.stdout is None:
            sys.stdout = log_file
        if sys.stderr is None:
            sys.stderr = log_file


def is_server_running(url: str) -> bool:
    try:
        resp = httpx.get(f"{url}/api/health", timeout=0.8)
        return resp.status_code == 200
    except Exception:
        return False


def open_app_window(url: str) -> None:
    browser_exe = find_app_browser()
    if browser_exe:
        subprocess.Popen([browser_exe, f"--app={url}"])
        return
    webbrowser.open(url)


def main() -> int:
    _ensure_safe_stdio()
    parser = argparse.ArgumentParser(description="Run Muscle Memory local server.")
    parser.add_argument("--port", type=int, default=int(os.environ.get("MUSCLE_MEMORY_PORT", 8765)))
    parser.add_argument("--open", action="store_true", help="Open app window once server is ready.")
    args = parser.parse_args()

    url = f"http://127.0.0.1:{args.port}"
    if is_server_running(url):
        if args.open:
            open_app_window(url)
        return 0

    app = create_app(project_root=PROJECT_ROOT)
    server = make_server("127.0.0.1", args.port, app, threaded=True)

    if args.open:
        def _open_when_ready() -> None:
            for _ in range(30):
                if is_server_running(url):
                    open_app_window(url)
                    return
                time.sleep(0.15)
        threading.Thread(target=_open_when_ready, daemon=True).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
