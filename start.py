#!/usr/bin/env python3
"""Unified Studio Launcher for Zero-Shot Voice Cloning & TTS Studio.

Starts and monitors with auto-restart:
1. FastAPI Backend (http://127.0.0.1:8000)
2. Vite + React Frontend (http://localhost:5173)
"""

import os
import sys

# Ensure UTF-8 output encoding on Windows consoles
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

import shutil
import subprocess
import time
import threading
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = ROOT_DIR / "backend"
FRONTEND_DIR = ROOT_DIR / "frontend"
VENV_DIR = ROOT_DIR / ".venv"

stop_event = threading.Event()


def check_prerequisites():
    """Verify system prerequisites (FFmpeg, Node, Python venv)."""
    print("\n[+] Checking studio prerequisites...")

    # 1. FFmpeg
    ffmpeg_path = shutil.which("ffmpeg")
    if not ffmpeg_path:
        print("[!] Error: FFmpeg not found on system PATH.")
        print("    FFmpeg is required for multi-format audio decoding (.m4a, .mp3, etc.).")
        print("    Please install FFmpeg and add it to your PATH.")
        sys.exit(1)
    print(f"    - FFmpeg: {ffmpeg_path}")

    # 2. Node
    node_path = shutil.which("node")
    if not node_path:
        print("[!] Error: node not found on system PATH.")
        print("    Node.js is required to run the React Vite frontend.")
        sys.exit(1)
    print(f"    - Node:   {node_path}")

    # 3. Python interpreter in virtualenv or current
    python_exe = sys.executable
    if (VENV_DIR / "Scripts" / "python.exe").exists():
        python_exe = str(VENV_DIR / "Scripts" / "python.exe")
    elif (VENV_DIR / "bin" / "python").exists():
        python_exe = str(VENV_DIR / "bin" / "python")
    print(f"    - Python: {python_exe}\n")

    return python_exe, node_path


def run_managed_process(cmd, cwd, env=None, name="Service"):
    """Run process with automatic retry and restart on unexpected non-zero exit."""
    while not stop_event.is_set():
        try:
            print(f"> [{name}] Starting...")
            proc = subprocess.Popen(
                cmd,
                cwd=str(cwd),
                env=env,
                stdin=subprocess.DEVNULL,
            )

            while proc.poll() is None:
                if stop_event.is_set():
                    proc.terminate()
                    try:
                        proc.wait(timeout=3)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                    return
                time.sleep(1)

            exit_code = proc.returncode
            if stop_event.is_set():
                return

            if exit_code != 0:
                print(f"[!] [{name}] Exited with code {exit_code}. Auto-restarting in 5s...")
                time.sleep(5)
            else:
                print(f"[+] [{name}] Exited normally with code 0.")
                return

        except Exception as err:
            if stop_event.is_set():
                return
            print(f"[!] [{name}] Error: {err}. Retrying in 5s...")
            time.sleep(5)


def main():
    python_exe, node_exe = check_prerequisites()

    print("=" * 65)
    print("  Zero-Shot Voice Cloning & Text-to-Speech Studio")
    print("=" * 65)

    backend_env = os.environ.copy()
    backend_env["PYTHONPATH"] = str(BACKEND_DIR)

    backend_cmd = [
        python_exe,
        "-m",
        "uvicorn",
        "app.main:app",
        "--host",
        "127.0.0.1",
        "--port",
        "8000",
    ]

    vite_script = FRONTEND_DIR / "node_modules" / "vite" / "bin" / "vite.js"
    frontend_cmd = [node_exe, str(vite_script)]

    backend_thread = threading.Thread(
        target=run_managed_process,
        kwargs={
            "cmd": backend_cmd,
            "cwd": BACKEND_DIR,
            "env": backend_env,
            "name": "FastAPI Backend",
        },
        daemon=True,
    )

    frontend_thread = threading.Thread(
        target=run_managed_process,
        kwargs={
            "cmd": frontend_cmd,
            "cwd": FRONTEND_DIR,
            "env": None,
            "name": "Vite Frontend",
        },
        daemon=True,
    )

    backend_thread.start()
    time.sleep(1.5)
    frontend_thread.start()

    print("\n" + "=" * 65)
    print(" Studio is ready!")
    print(" Web Studio: http://localhost:5173")
    print(" API Docs:   http://127.0.0.1:8000/docs")
    print(" Press Ctrl+C to stop both servers.")
    print("=" * 65 + "\n")

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nStopping studio servers...")
        stop_event.set()
        backend_thread.join(timeout=3)
        frontend_thread.join(timeout=3)
        print("All servers stopped cleanly.")


if __name__ == "__main__":
    main()
