#!/usr/bin/env python3
"""Voice Clone Studio - Native Windows Desktop Application.

Launches the local zero-shot voice cloning studio as a standalone native desktop app:
- Instant UI startup via embedded splash screen
- Embedded FastAPI server running locally on 127.0.0.1
- Native modern Edge WebView2 window via pywebview
- Custom studio icon, dark mode (#09090b) initialization
- Automatic desktop shortcut management
- Clean background thread lifecycle & graceful shutdown
"""

import os
import sys
import time
import socket
import logging
import argparse
import threading
import urllib.request
from pathlib import Path

# Base Paths
ROOT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = ROOT_DIR / "backend"
FRONTEND_DIR = ROOT_DIR / "frontend"
DIST_DIR = FRONTEND_DIR / "dist"
ASSETS_DIR = ROOT_DIR / "assets"
ICON_PATH = ASSETS_DIR / "app_icon.ico"

# Add backend directory to python search path
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

os.environ["PYTHONPATH"] = str(BACKEND_DIR)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("desktop_app")

SPLASH_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <style>
    * { margin: 0; padding: 0; box-sizing: border-box; }
    body {
      background-color: #09090b;
      color: #f4f4f5;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      height: 100vh;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      user-select: none;
      overflow: hidden;
    }
    .card {
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 18px;
    }
    .logo-box {
      width: 68px;
      height: 68px;
      border-radius: 18px;
      background: linear-gradient(135deg, #10b981 0%, #06b6d4 50%, #6366f1 100%);
      display: flex;
      align-items: center;
      justify-content: center;
      box-shadow: 0 0 35px rgba(16, 185, 129, 0.4);
      animation: pulse 2s infinite ease-in-out;
    }
    @keyframes pulse {
      0%, 100% { transform: scale(1); box-shadow: 0 0 35px rgba(16, 185, 129, 0.35); }
      50% { transform: scale(1.05); box-shadow: 0 0 50px rgba(16, 185, 129, 0.6); }
    }
    .soundwave {
      display: flex;
      align-items: center;
      gap: 4px;
      height: 28px;
    }
    .bar {
      width: 4px;
      background: #ffffff;
      border-radius: 2px;
      animation: wave 1.2s infinite ease-in-out;
    }
    .bar:nth-child(1) { height: 12px; animation-delay: 0.1s; }
    .bar:nth-child(2) { height: 22px; animation-delay: 0.2s; }
    .bar:nth-child(3) { height: 28px; animation-delay: 0.3s; }
    .bar:nth-child(4) { height: 18px; animation-delay: 0.4s; }
    .bar:nth-child(5) { height: 10px; animation-delay: 0.5s; }
    @keyframes wave {
      0%, 100% { transform: scaleY(0.6); }
      50% { transform: scaleY(1.1); }
    }
    .title {
      font-size: 22px;
      font-weight: 700;
      letter-spacing: -0.02em;
      background: linear-gradient(to right, #ffffff, #a1a1aa);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
    }
    .subtitle {
      font-size: 13px;
      color: #a1a1aa;
      display: flex;
      align-items: center;
      gap: 8px;
    }
    .spinner {
      width: 14px;
      height: 14px;
      border: 2px solid #27272a;
      border-top-color: #10b981;
      border-radius: 50%;
      animation: spin 0.8s linear infinite;
    }
    @keyframes spin {
      to { transform: rotate(360deg); }
    }
  </style>
</head>
<body>
  <div class="card">
    <div class="logo-box">
      <div class="soundwave">
        <div class="bar"></div>
        <div class="bar"></div>
        <div class="bar"></div>
        <div class="bar"></div>
        <div class="bar"></div>
      </div>
    </div>
    <div class="title">Voice Clone Studio</div>
    <div class="subtitle">
      <div class="spinner"></div>
      <span>Starting Neural Studio Engine...</span>
    </div>
  </div>
</body>
</html>
"""


def find_free_port(preferred_port: int = 8000) -> int:
    """Find an available TCP port, attempting preferred_port first."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind(("127.0.0.1", preferred_port))
            return preferred_port
        except OSError:
            pass

    # Pick dynamic available port
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def verify_frontend_build() -> bool:
    """Ensure compiled production frontend assets exist."""
    index_file = DIST_DIR / "index.html"
    if not index_file.exists():
        logger.warning("Compiled frontend not found at %s. Attempting build...", DIST_DIR)
        import subprocess

        npm_exe = "npm.cmd" if sys.platform == "win32" else "npm"
        try:
            subprocess.run([npm_exe, "run", "build"], cwd=str(FRONTEND_DIR), check=True)
            return (DIST_DIR / "index.html").exists()
        except Exception as e:
            logger.error("Failed to build frontend automatically: %s", e)
            return False
    return True


def wait_for_server(url: str, timeout_sec: float = 15.0) -> bool:
    """Poll the backend health endpoint until it is ready."""
    start_time = time.time()
    health_url = f"{url}/api/health"
    while time.time() - start_time < timeout_sec:
        try:
            with urllib.request.urlopen(health_url, timeout=0.8) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            time.sleep(0.1)
    return False


def run_desktop_app(port: int = 8000, test_mode: bool = False):
    """Launch the embedded FastAPI server and PyWebView desktop window."""
    import uvicorn
    import webview

    port = find_free_port(port)
    server_url = f"http://127.0.0.1:{port}"
    logger.info("Starting studio application backend on %s...", server_url)

    # Initialize uvicorn server in a background daemon thread
    config = uvicorn.Config(
        "app.main:app",
        host="127.0.0.1",
        port=port,
        log_level="warning",
        workers=1,
    )
    server = uvicorn.Server(config)

    server_thread = threading.Thread(target=server.run, daemon=True)
    server_thread.start()

    if test_mode:
        if not wait_for_server(server_url, timeout_sec=15.0):
            server.should_exit = True
            return 1
        logger.info("Studio backend is healthy and responding.")
        logger.info("Test mode flag set. Exiting cleanly without launching GUI.")
        server.should_exit = True
        server_thread.join(timeout=3.0)
        return 0

    icon_arg = str(ICON_PATH) if ICON_PATH.exists() else None

    # Launch desktop window immediately with instantaneous loading splash
    logger.info("Opening studio desktop window...")
    window = webview.create_window(
        title="Voice Clone Studio",
        html=SPLASH_HTML,
        width=1280,
        height=820,
        min_size=(1050, 680),
        background_color="#09090b",
        text_select=True,
    )

    def on_window_ready():
        """Runs concurrently right after the native window renders."""
        logger.info("Window visible. Connecting to studio backend...")
        if wait_for_server(server_url, timeout_sec=20.0):
            logger.info("Studio backend connected. Loading workbench UI.")
            window.load_url(server_url)
        else:
            logger.error("Studio server failed to become responsive.")

    try:
        # webview.start blocks until the user closes the window
        webview.start(func=on_window_ready, icon=icon_arg, private_mode=False)
    finally:
        logger.info("Studio window closed. Shutting down backend server...")
        server.should_exit = True
        server_thread.join(timeout=3.0)
        logger.info("Studio application stopped cleanly.")

    return 0


def main():
    parser = argparse.ArgumentParser(description="Voice Clone Studio Native Desktop App")
    parser.add_argument("--port", type=int, default=8000, help="Local port for embedded server")
    parser.add_argument("--test", action="store_true", help="Bypass GUI loop for automated testing")
    parser.add_argument("--setup-shortcuts", action="store_true", help="Create Desktop and Start Menu shortcuts")

    args = parser.parse_args()

    if args.setup_shortcuts:
        from scripts.create_shortcuts import create_shortcuts
        success = create_shortcuts()
        sys.exit(0 if success else 1)

    verify_frontend_build()
    sys.exit(run_desktop_app(port=args.port, test_mode=args.test))


if __name__ == "__main__":
    main()
