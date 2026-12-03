"""Create an independent bridge package without changing any existing bridge."""
from __future__ import annotations

import json
from pathlib import Path

from .catalog import BRIDGE_ID, LOCAL_BRIDGES_DIR
from .paths import REPO_ROOT


def create_bridge(bridge_id: str, name: str, *, destination: Path | None = None) -> Path:
    if not BRIDGE_ID.fullmatch(bridge_id) or not name.strip():
        raise ValueError("Use a lowercase bridge ID with letters, digits, and underscores")
    destination = (destination or LOCAL_BRIDGES_DIR).resolve()
    if destination == REPO_ROOT or REPO_ROOT in destination.parents:
        raise ValueError("Private bridges must stay outside the shared repository")
    destination.mkdir(parents=True, exist_ok=True)
    folder = destination / bridge_id
    # mkdir is exclusive: existing bridge scripts are never replaced.
    folder.mkdir()
    (folder / "__init__.py").write_text('"""Independent bridge package."""\n', encoding="utf-8")
    manifest = {"id": bridge_id, "name": name.strip(), "description": "New bridge template", "required_paths": [], "status_tool": "connection_status",
                "access": ["Template only; no app access until you implement it"]}
    (folder / "bridge.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    script = '''"""Implement this bridge here; keep its tools out of the manager core."""
from mcp.server.fastmcp import FastMCP

mcp = FastMCP(BRIDGE_NAME)


@mcp.tool()
def connection_status() -> dict:
    """Verify the bridge template responds; no application integration yet."""
    return {"ok": True, "implementation": "template"}


if __name__ == "__main__":
    mcp.run(transport="stdio")
'''.replace("BRIDGE_NAME", repr(name.strip()))
    (folder / "bridge.py").write_text(script, encoding="utf-8")
    return folder
