"""Desktop and Start Menu Shortcut Creator for Voice Clone Studio."""

import sys
import subprocess
from pathlib import Path


def create_shortcuts() -> bool:
    """Create Windows Desktop and Start Menu shortcuts pointing to pythonw.exe desktop_app.py."""
    root_dir = Path(__file__).resolve().parent.parent
    desktop_dir = Path.home() / "Desktop"
    start_menu_dir = Path.home() / "AppData" / "Roaming" / "Microsoft" / "Windows" / "Start Menu" / "Programs"

    pythonw_path = root_dir / ".venv" / "Scripts" / "pythonw.exe"
    script_path = root_dir / "desktop_app.py"
    icon_path = root_dir / "assets" / "app_icon.ico"

    if not pythonw_path.exists():
        pythonw_path = Path(sys.executable).parent / "pythonw.exe"

    targets = [
        desktop_dir / "Voice Clone Studio.lnk",
        start_menu_dir / "Voice Clone Studio.lnk",
    ]

    ps_script = f"""
$WshShell = New-Object -ComObject WScript.Shell

$targets = @('{str(targets[0])}', '{str(targets[1])}')
foreach ($t in $targets) {{
    $parent = Split-Path -Path $t -Parent
    if (!(Test-Path $parent)) {{
        New-Item -ItemType Directory -Path $parent -Force | Out-Null
    }}
    $Shortcut = $WshShell.CreateShortcut($t)
    $Shortcut.TargetPath = '{str(pythonw_path)}'
    $Shortcut.Arguments = '"{str(script_path)}"'
    $Shortcut.WorkingDirectory = '{str(root_dir)}'
    $Shortcut.IconLocation = '{str(icon_path)}'
    $Shortcut.Description = 'Voice Clone Studio - Zero-Shot Neural Voice Cloning & TTS Studio'
    $Shortcut.Save()
    Write-Host "Created shortcut: $t"
}}
"""
    result = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_script],
        capture_output=True,
        text=True,
    )

    if result.returncode == 0:
        print("[+] Shortcuts created successfully:")
        for t in targets:
            if t.exists():
                print(f"    - {t}")
        return True
    else:
        print(f"[!] Error creating shortcuts: {result.stderr}")
        return False


if __name__ == "__main__":
    create_shortcuts()
