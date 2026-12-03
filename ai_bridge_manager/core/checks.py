"""Bounded MCP handshakes and explicitly declared read-only status checks."""
from __future__ import annotations
import asyncio
import hashlib
import json
import os
from pathlib import Path
import time
from .catalog import Bridge
from .paths import DATA_DIR, REPO_ROOT, SETTINGS_FILE, settings
from .runtime import bridge_command

CHECKS_DIR = DATA_DIR / "checks"


def fingerprint(bridge: Bridge, *, configuration: dict | None = None) -> str:
    values = {"launch": bridge_command(bridge.id), "settings": configuration if configuration is not None else settings(),
              "manifest": (bridge.folder / "bridge.json").read_text(encoding="utf-8"),
              "script": hashlib.sha256((bridge.folder / "bridge.py").read_bytes()).hexdigest(),
              "external_launch": hashlib.sha256((bridge.folder / "launch.json").read_bytes()).hexdigest() if (bridge.folder / "launch.json").exists() else None}
    values["helpers"] = {str(path.relative_to(bridge.folder)): hashlib.sha256(path.read_bytes()).hexdigest()
                         for path in sorted(bridge.folder.rglob("*.py")) if "__pycache__" not in path.parts}
    from .runtime import frozen, worker_executable
    if frozen():
        values["worker"] = hashlib.sha256(Path(worker_executable()).read_bytes()).hexdigest()
    return hashlib.sha256(json.dumps(values, sort_keys=True).encode()).hexdigest()


async def probe(command: list[str], *, cwd: str | None = None, env: dict | None = None,
                status_tool: str = "", timeout: float = 30, status_timeout: float = 10) -> dict:
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    launch_env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1",
                  "AI_BRIDGE_DATA_DIR": str(DATA_DIR), "AI_BRIDGE_SETTINGS": str(SETTINGS_FILE)}
    if env:
        launch_env.update(env)
    result = {"ok": False, "mcp_ready": False, "tools": [], "checked_at": time.time(),
              "status_checked": False, "app_status": None}
    CHECKS_DIR.mkdir(parents=True, exist_ok=True)
    with (CHECKS_DIR / "last-worker.log").open("w", encoding="utf-8") as log:
        try:
            server = StdioServerParameters(command=command[0], args=command[1:], cwd=cwd, env=launch_env)
            async with asyncio.timeout(timeout):
                async with stdio_client(server, errlog=log) as (read, write):
                    async with ClientSession(read, write) as session:
                        response = await session.initialize()
                        listing = await session.list_tools()
                        result.update(ok=True, mcp_ready=True,
                                      server=response.serverInfo.model_dump(),
                                      tools=[{"name": item.name, "description": (item.description or "")[:700]}
                                             for item in listing.tools[:512]])
                        if status_tool and any(item.name == status_tool for item in listing.tools):
                            async with asyncio.timeout(status_timeout):
                                status = await session.call_tool(status_tool, {})
                            result["status_checked"] = True
                            result["status_error"] = bool(status.isError)
                            result["app_status"] = getattr(status, "structuredContent", None)
                            if result["app_status"] is None:
                                result["app_status"] = "\n".join(getattr(x, "text", "") for x in status.content)[:12000]
        except Exception as exc:
            if result["mcp_ready"]:
                result.update(ok=True, status_error=True,
                              error="Bridge handshake passed; the app status query was unavailable or timed out.")
            else:
                result.update(ok=False,
                              error="Connection check failed: " + type(exc).__name__ + ". See the private worker log.")
    return result


def check_bridge(bridge: Bridge, *, app_status: bool = True) -> dict:
    result = asyncio.run(probe(bridge_command(bridge.id), cwd=str(REPO_ROOT),
                              status_tool=bridge.status_tool if app_status else ""))
    result.update(id=bridge.id, fingerprint=fingerprint(bridge))
    CHECKS_DIR.mkdir(parents=True, exist_ok=True)
    path = CHECKS_DIR / (bridge.id + ".json")
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)
    return result


def require_current_check(bridge: Bridge) -> dict:
    path = CHECKS_DIR / (bridge.id + ".json")
    try:
        result = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError("Check the connection before registering this bridge") from exc
    if not result.get("mcp_ready") or time.time() - result.get("checked_at", 0) > 600 or result.get("fingerprint") != fingerprint(bridge):
        raise ValueError("The connection check is missing, expired, or settings changed. Run it again.")
    return result
