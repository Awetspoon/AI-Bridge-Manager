"""Local connection state and narrowly scoped Codex configuration changes."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shutil
import sys
import time
import tomllib

import tomlkit

from .paths import CODEX_CONFIG, DATA_DIR, REPO_ROOT, SETTINGS_FILE

CONFIG = CODEX_CONFIG
REGISTRY = DATA_DIR / "bridges.json"
SESSIONS = DATA_DIR / "sessions"
ROLLBACK = DATA_DIR / "codex-config-rollback.toml"
ID_PATTERN = re.compile(r"[a-zA-Z0-9_-]{1,64}\Z")


def _atomic_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(content, encoding="utf-8")
    os.replace(temporary, path)


def _codex_servers() -> dict:
    if not CONFIG.is_file():
        return {}
    with CONFIG.open("rb") as stream:
        servers = tomllib.load(stream).get("mcp_servers", {})
    if not isinstance(servers, dict):
        raise ValueError("The AI client connection configuration must contain a server table")
    return servers


def load() -> dict:
    if not REGISTRY.exists():
        return {"version": 1, "bridges": []}
    data = json.loads(REGISTRY.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("bridges"), list):
        raise ValueError("Invalid local bridge registry")
    seen = set()
    for entry in data["bridges"]:
        if (not isinstance(entry, dict) or not isinstance(entry.get("id"), str)
                or not ID_PATTERN.fullmatch(entry["id"]) or entry["id"] in seen
                or not isinstance(entry.get("name"), str)):
            raise ValueError("Invalid connection record in the private bridge registry")
        seen.add(entry["id"])
        if any(key in entry and not isinstance(entry[key], str) for key in ("command", "cwd", "icon", "program")):
            raise ValueError("Invalid connection paths in the private bridge registry")
        if "args" in entry and (not isinstance(entry["args"], list) or not all(isinstance(arg, str) for arg in entry["args"])):
            raise ValueError("Invalid connection arguments in the private bridge registry")
    return data


def save(data: dict) -> None:
    _atomic_text(REGISTRY, json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def discover() -> dict:
    """Discover local stdio connections. Credentials stay in the Codex config."""
    data = load()
    seen = {entry["id"] for entry in data["bridges"]}
    changed = False
    for key, config in _codex_servers().items():
        if key == "node_repl" or key in seen or not ID_PATTERN.fullmatch(key) or not isinstance(config, dict):
            continue
        command, args = config.get("command"), config.get("args", [])
        if not isinstance(command, str) or not command or not isinstance(args, list) or not all(isinstance(x, str) for x in args):
            continue
        data["bridges"].append({
            "id": key, "name": key.replace("_", " ").replace("-", " ").title(),
            "program": "", "icon": "", "command": command, "args": args,
            "enabled": True, "managed": False, "source": "Codex MCP",
        })
        changed = True
    if changed:
        save(data)
    return data


def get_bridge(bridge_id: str) -> dict | None:
    return next((entry for entry in load()["bridges"] if entry["id"] == bridge_id), None)


def set_enabled(ids: list[str], enabled: bool) -> int:
    data, count = load(), 0
    for entry in data["bridges"]:
        if entry["id"] in ids and entry.get("managed") and entry.get("enabled") != enabled:
            entry["enabled"] = enabled
            count += 1
    if count:
        save(data)
    return count


def is_live(bridge_id: str) -> bool:
    if not ID_PATTERN.fullmatch(bridge_id):
        return False
    for file in SESSIONS.glob(bridge_id + "-*.json"):
        try:
            record = json.loads(file.read_text(encoding="utf-8"))
            if time.time() - float(record.get("time", 0)) < 8:
                return True
        except (OSError, ValueError, TypeError):
            continue
    return False


def console_python() -> str:
    from .runtime import worker_executable
    return worker_executable()


def _proxy_args(bridge_id: str) -> list[str]:
    from .runtime import proxy_command
    return proxy_command(bridge_id)[1:]


def _commit_config(original: str, updated: str, data: dict) -> None:
    """Validate before writing, and recover config/state if a write fails."""
    tomllib.loads(updated)
    old_registry = REGISTRY.read_text(encoding="utf-8") if REGISTRY.exists() else None
    old_rollback = ROLLBACK.read_text(encoding="utf-8") if ROLLBACK.exists() else None
    existed = CONFIG.exists()
    try:
        _atomic_text(ROLLBACK, original)
        _atomic_text(CONFIG, updated)
        save(data)
    except Exception:
        if existed:
            _atomic_text(CONFIG, original)
        else:
            CONFIG.unlink(missing_ok=True)
        for path, previous in ((REGISTRY, old_registry), (ROLLBACK, old_rollback)):
            if previous is None:
                path.unlink(missing_ok=True)
            else:
                _atomic_text(path, previous)
        raise


def install_proxy(bridge_id: str) -> str:
    data = discover()
    entry = next((item for item in data["bridges"] if item["id"] == bridge_id), None)
    if not entry:
        raise ValueError("Unknown bridge")
    if entry.get("managed"):
        return "Already managed"
    original = CONFIG.read_text(encoding="utf-8")
    document = tomlkit.parse(original)
    server = document["mcp_servers"][bridge_id]
    # Refresh the launch details from the config when control is enabled.
    entry["command"] = str(server["command"])
    entry["args"] = list(server.get("args", []))
    if (Path(entry["command"]).resolve() == (REPO_ROOT / "proxy.py").resolve() or str(REPO_ROOT / "proxy.py") in entry["args"]
            or (Path(entry["command"]).name == "AI Bridge Worker.exe" and entry["args"][:1] == ["proxy"])):
        raise ValueError("This connection already uses a manager proxy; restore its registry first")
    server["command"] = console_python()
    server["args"] = _proxy_args(bridge_id)
    # env, env_vars, cwd, timeouts, and tool policies remain in the same table.
    entry["managed"] = True
    _commit_config(original, tomlkit.dumps(document), data)
    return "Bridge managed. Reopen your AI client once to load the bridge."


def register_local_bridge(*, bridge_id: str, name: str, command: str,
                          args: list[str], program: str = "", icon: str = "",
                          source: str = "Local bridge", cwd: str = "") -> str:
    if not ID_PATTERN.fullmatch(bridge_id) or not name.strip():
        raise ValueError("Invalid bridge ID or name")
    if not (Path(command).is_file() or shutil.which(command)) or not all(isinstance(x, str) for x in args):
        raise ValueError("Bridge executable or arguments are invalid")
    data = discover()
    if any(entry["id"] == bridge_id for entry in data["bridges"]):
        return "Already registered; no duplicate added"
    original = CONFIG.read_text(encoding="utf-8") if CONFIG.exists() else ""
    document = tomlkit.parse(original)
    if "mcp_servers" not in document:
        document["mcp_servers"] = tomlkit.table()
    if bridge_id in document["mcp_servers"]:
        raise ValueError("This ID already belongs to a different Codex connection")
    table = tomlkit.table()
    table["command"] = console_python()
    table["args"] = _proxy_args(bridge_id)
    if cwd:
        table["cwd"] = cwd
    document["mcp_servers"][bridge_id] = table
    data["bridges"].append({
        "id": bridge_id, "name": name.strip(), "command": command, "args": list(args),
        "program": program, "icon": icon, "enabled": True, "managed": True, "source": source,
    })
    _commit_config(original, tomlkit.dumps(document), data)
    return "Bridge added. Reopen your AI client once to load its tools."
