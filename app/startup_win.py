"""Windows startup shortcut and standalone app-window browser detection."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

SHORTCUT_NAME = "MuscleMemory.lnk"


def get_startup_shortcut_path() -> Path:
    """Return the per-user Windows Startup shortcut path (no admin required)."""
    appdata = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
    return Path(appdata) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup" / SHORTCUT_NAME


def get_startup_status(project_root: Path) -> dict[str, Any]:
    """Check whether Windows Startup auto-launch shortcut exists."""
    shortcut = get_startup_shortcut_path()
    launcher = project_root / "launch.vbs"
    return {
        "enabled": shortcut.exists(),
        "shortcut_path": str(shortcut),
        "launcher_path": str(launcher),
        "supported": os.name == "nt",
    }


def set_startup_enabled(enabled: bool, project_root: Path) -> dict[str, Any]:
    """Create or remove the per-user Windows Startup shortcut pointing to launch.vbs."""
    shortcut = get_startup_shortcut_path()
    launcher = (project_root / "launch.vbs").resolve()
    if os.name != "nt":
        return {
            "enabled": False,
            "shortcut_path": str(shortcut),
            "launcher_path": str(launcher),
            "supported": False,
        }

    if not enabled:
        if shortcut.exists():
            shortcut.unlink()
        return get_startup_status(project_root)

    shortcut.parent.mkdir(parents=True, exist_ok=True)
    wscript_exe = Path(os.environ.get("WINDIR", r"C:\Windows")) / "System32" / "wscript.exe"

    try:
        import win32com.client  # type: ignore

        shell = win32com.client.Dispatch("WScript.Shell")
        lnk = shell.CreateShortCut(str(shortcut))
        lnk.TargetPath = str(wscript_exe)
        lnk.Arguments = f'//B "{launcher}"'
        lnk.WorkingDirectory = str(project_root.resolve())
        lnk.Description = "Launch Muscle Memory Local AI Fitness HUD"
        lnk.Save()
    except Exception:
        ps_script = (
            "$ws = New-Object -ComObject WScript.Shell; "
            f"$s = $ws.CreateShortcut('{str(shortcut).replace("'", "''")}'); "
            f"$s.TargetPath = '{str(wscript_exe).replace("'", "''")}'; "
            f"$s.Arguments = '//B \"{str(launcher).replace("'", "''")}\"'; "
            f"$s.WorkingDirectory = '{str(project_root.resolve()).replace("'", "''")}'; "
            "$s.Save()"
        )
        subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_script],
            check=True,
            capture_output=True,
            text=True,
        )
    return get_startup_status(project_root)


def find_app_browser() -> str | None:
    """Locate Microsoft Edge or Google Chrome executable for --app window mode."""
    local_app = os.environ.get("LOCALAPPDATA", "")
    candidates = [
        shutil.which("msedge"),
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        str(Path(local_app) / "Microsoft" / "Edge" / "Application" / "msedge.exe") if local_app else None,
        shutil.which("chrome"),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        str(Path(local_app) / "Google" / "Chrome" / "Application" / "chrome.exe") if local_app else None,
    ]
    for candidate in candidates:
        if candidate and Path(candidate).exists():
            return candidate
    return None
