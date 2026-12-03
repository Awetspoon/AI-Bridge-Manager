"""Machine-local paths and explicit adapter settings; imports never write files."""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = Path(os.environ.get(
    "AI_BRIDGE_DATA_DIR",
    str(Path.home() / ".ai-bridge-manager"),
)).expanduser().resolve()
SETTINGS_FILE = Path(os.environ.get("AI_BRIDGE_SETTINGS", str(DATA_DIR / "settings.json"))).expanduser().resolve()
CODEX_CONFIG = Path(os.environ.get(
    "AI_BRIDGE_CODEX_CONFIG",
    str(Path(os.environ.get("CODEX_HOME", str(Path.home() / ".codex"))) / "config.toml"),
)).expanduser().resolve()


def settings() -> dict:
    if not SETTINGS_FILE.exists():
        return {}
    try:
        value = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError("Cannot read local bridge settings: " + str(SETTINGS_FILE)) from exc
    if not isinstance(value, dict):
        raise ValueError("Local settings must be a JSON object")
    return value


def configured_path(key: str, executable: str = "") -> Path:
    configured = settings().get("paths", {})
    if not isinstance(configured, dict):
        raise ValueError("paths must be a JSON object")
    value = configured.get(key, "")
    if value:
        if not isinstance(value, str) or not Path(value).expanduser().is_absolute():
            raise ValueError("Use an absolute path for setting: " + key)
        return Path(value).expanduser().resolve()
    discovered = shutil.which(executable) if executable else None
    # An unset directory must never resolve to the current directory.
    return Path(discovered).resolve() if discovered else DATA_DIR / "unconfigured" / key


def source_roots(key: str = "source_roots") -> list[Path]:
    configured = settings()
    values = configured.get(key, configured.get("source_roots", []))
    if not isinstance(values, list) or not all(isinstance(x, str) and x and Path(x).expanduser().is_absolute() for x in values):
        raise ValueError("source_roots must contain absolute folder paths")
    return [Path(value).expanduser().resolve() for value in values]
