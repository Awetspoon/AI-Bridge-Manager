"""Find supported installations using bridge manifests, without launching apps."""
from __future__ import annotations
import glob
import os
from pathlib import Path
import shutil
from .catalog import Bridge, available_bridges
from .paths import configured_path


def tokens() -> dict[str, str]:
    home = Path.home()
    return {
        "home": str(home), "desktop": str(home / "Desktop"),
        "local_appdata": os.environ.get("LOCALAPPDATA", str(home / "AppData" / "Local")),
        "program_files": os.environ.get("ProgramFiles", r"C:\Program Files"),
        "program_files_x86": os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
    }


def detect_bridge(bridge: Bridge) -> dict:
    found = {}
    for rule in bridge.detection:
        key = rule.get("setting")
        if not isinstance(key, str):
            continue
        candidates = [configured_path(key)]
        for name in rule.get("executables", []):
            if isinstance(name, str):
                executable = shutil.which(name)
                if executable:
                    candidates.append(Path(executable))
        for pattern in rule.get("patterns", []):
            if not isinstance(pattern, str):
                continue
            try:
                expanded = pattern.format_map(tokens())
            except KeyError:
                continue
            candidates.extend(Path(value) for value in glob.glob(expanded)[:50])
        for candidate in candidates:
            try:
                valid = candidate.is_dir() if rule.get("kind") == "directory" else candidate.is_file()
                if valid:
                    found[key] = str(candidate.resolve())
                    break
            except OSError:
                continue
    for key in bridge.required_paths:
        if key in found:
            continue
        candidate = configured_path(key)
        try:
            if candidate.exists():
                found[key] = str(candidate)
        except OSError:
            pass
    missing = [key for key in bridge.required_paths if key not in found]
    return {"id": bridge.id, "name": bridge.name, "found": found, "missing": missing,
            "ready_to_check": not missing, "has_app_paths": bool(found)}


def detect_all() -> list[dict]:
    return [detect_bridge(bridge) for bridge in available_bridges()]
