"""Desktop Application Container Verification Test Suite."""

import sys
import subprocess
from pathlib import Path
import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if not (ROOT_DIR / "desktop_app.py").exists():
    ROOT_DIR = Path(__file__).resolve().parent.parent

if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from desktop_app import find_free_port, verify_frontend_build, DIST_DIR


class TestDesktopAppContainer:
    """Verify Desktop Application packaging and orchestration."""

    def test_frontend_dist_built(self):
        """Verify compiled production React assets exist."""
        assert verify_frontend_build() is True
        index_file = DIST_DIR / "index.html"
        assert index_file.exists()
        assert index_file.stat().st_size > 500

    def test_free_port_discovery(self):
        """Verify port allocator returns a valid port."""
        port = find_free_port(9999)
        assert isinstance(port, int)
        assert 1024 <= port <= 65535

    def test_desktop_app_headless_run(self):
        """Verify desktop_app.py initializes backend, passes health check, and exits cleanly."""
        python_exe = sys.executable
        desktop_script = ROOT_DIR / "desktop_app.py"

        res = subprocess.run(
            [python_exe, str(desktop_script), "--test"],
            cwd=str(ROOT_DIR),
            capture_output=True,
            text=True,
            timeout=30,
        )

        assert res.returncode == 0
        assert "Studio backend is healthy and responding" in res.stderr or "Studio backend is healthy and responding" in res.stdout

    def test_desktop_shortcut_creation(self):
        """Verify desktop shortcut exists."""
        desktop_dir = Path.home() / "Desktop"
        shortcut_file = desktop_dir / "Voice Clone Studio.lnk"
        assert shortcut_file.exists(), f"Shortcut not found at {shortcut_file}"
        assert shortcut_file.stat().st_size > 0
