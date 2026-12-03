"""Discover each user's private bridge packages; the shared manager ships none."""
from __future__ import annotations
from dataclasses import dataclass
import importlib
import importlib.util
import json
from pathlib import Path
import re
import sys
import types
from .paths import DATA_DIR, REPO_ROOT, configured_path

LOCAL_BRIDGES_DIR = DATA_DIR / "bridges"
BRIDGE_ID = re.compile(r"[a-z][a-z0-9_]{0,63}\Z")


@dataclass(frozen=True)
class Bridge:
    id: str
    name: str
    description: str
    required_paths: tuple[str, ...]
    folder: Path
    access: tuple[str, ...] = ()
    status_tool: str = ""
    detection: tuple[dict, ...] = ()
    local: bool = True
    roots_setting: str = "source_roots"

    @property
    def module(self) -> str:
        return "ai_bridge_manager.bridges." + self.id + ".bridge"


def scan_bridges() -> tuple[list[Bridge], list[str]]:
    """Read independent packages, reporting faults without hiding healthy bridges."""
    bridges, issues = [], []
    try:
        manifests = [folder / "bridge.json" for folder in sorted(LOCAL_BRIDGES_DIR.iterdir())
                     if (folder / "bridge.json").is_file()]
    except FileNotFoundError:
        return [], []
    except OSError as exc:
        return [], ["Cannot read the private bridge folder: " + str(exc)]
    for manifest in manifests:
        folder = manifest.parent
        try:
            bridge = _read_bridge(folder, manifest)
        except (OSError, ValueError, TypeError) as exc:
            issues.append(folder.name + ": " + str(exc))
            continue
        bridges.append(bridge)
    return bridges, issues


def _read_bridge(folder: Path, manifest: Path) -> Bridge:
    if not BRIDGE_ID.fullmatch(folder.name) or folder.is_symlink() or folder.is_junction():
        raise ValueError("Use a regular folder with a lowercase bridge ID")
    data = json.loads(manifest.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("bridge.json must contain an object")
    if data.get("id") != folder.name or not isinstance(data.get("name"), str) or not data["name"].strip() or not (folder / "bridge.py").is_file():
        raise ValueError("Check the manifest ID, display name and bridge.py file")
    required, access, detection = data.get("required_paths", []), data.get("access", []), data.get("detect", [])
    if not all(isinstance(value, list) for value in (required, access, detection)):
        raise ValueError("Invalid bridge manifest lists: " + folder.name)
    if not all(isinstance(value, str) for value in required + access) or not all(isinstance(value, dict) for value in detection):
        raise ValueError("Invalid bridge manifest fields: " + folder.name)
    return Bridge(folder.name, data["name"], str(data.get("description", "")),
                  tuple(required), folder, tuple(access), str(data.get("status_tool", "")),
                  tuple(detection), True, str(data.get("roots_setting", "source_roots")))


def available_bridges() -> list[Bridge]:
    return scan_bridges()[0]


def get_bridge(bridge_id: str) -> Bridge:
    bridge = next((item for item in available_bridges() if item.id == bridge_id), None)
    if bridge is None:
        raise ValueError("No private bridge package is installed for this ID")
    return bridge


def load_bridge(bridge_id: str):
    bridge = get_bridge(bridge_id)
    parent = importlib.import_module("ai_bridge_manager.bridges")
    location = str(LOCAL_BRIDGES_DIR)
    if location not in parent.__path__:
        parent.__path__.append(location)
    package_name = bridge.module.rsplit(".", 1)[0]
    package = types.ModuleType(package_name)
    package.__path__ = [str(bridge.folder)]
    package.__package__ = package_name
    sys.modules[package_name] = package
    spec = importlib.util.spec_from_file_location(bridge.module, bridge.folder / "bridge.py")
    if spec is None or spec.loader is None:
        raise ValueError("Cannot load the selected private bridge script")
    module = importlib.util.module_from_spec(spec)
    sys.modules[bridge.module] = module
    spec.loader.exec_module(module)
    return module


def register_bridge(bridge_id: str) -> str:
    from .checks import require_current_check
    from .runtime import bridge_command
    from .store import register_local_bridge
    bridge = get_bridge(bridge_id)
    for key in bridge.required_paths:
        if not configured_path(key).exists():
            raise ValueError("Set paths." + key + " in the private settings before registering")
    require_current_check(bridge)
    command = bridge_command(bridge.id)
    return register_local_bridge(
        bridge_id=bridge.id, name=bridge.name, command=command[0],
        args=command[1:], cwd=str(DATA_DIR), source="Private bridge",
    )
