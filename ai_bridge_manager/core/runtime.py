"""Launch commands for source checkouts and the installed Windows bundle."""
from __future__ import annotations
from pathlib import Path
import sys
from .paths import DATA_DIR, REPO_ROOT, SETTINGS_FILE


def frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def worker_executable() -> str:
    if frozen():
        candidate = Path(sys.executable).with_name("AI Bridge Worker.exe")
        if not candidate.is_file():
            raise ValueError("The app's background worker is missing")
        return str(candidate)
    candidate = Path(sys.executable)
    if candidate.name.lower() == "pythonw.exe":
        candidate = candidate.with_name("python.exe")
    return str(candidate)


def proxy_command(bridge_id: str) -> list[str]:
    if frozen():
        return [worker_executable(), "proxy", bridge_id, str(DATA_DIR), str(SETTINGS_FILE)]
    return [worker_executable(), "-u", str(REPO_ROOT / "proxy.py"),
            bridge_id, str(DATA_DIR), str(SETTINGS_FILE)]


def bridge_command(bridge_id: str) -> list[str]:
    if frozen():
        return [worker_executable(), "serve", bridge_id]
    return [worker_executable(), "-u", str(REPO_ROOT / "desktop.py"), "serve", bridge_id]
