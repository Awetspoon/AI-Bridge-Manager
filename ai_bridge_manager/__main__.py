"""Launch the manager or manage independent bridge packages."""
from __future__ import annotations

import argparse
import json

from .core.paths import CODEX_CONFIG, DATA_DIR, REPO_ROOT, SETTINGS_FILE


def main() -> int:
    parser = argparse.ArgumentParser(prog="ai_bridge_manager")
    sub = parser.add_subparsers(dest="action")
    sub.add_parser("paths", help="Show this machine's local settings paths")
    sub.add_parser("init", help="Create fresh local settings without importing any data")
    sub.add_parser("bridges", help="List available bridge packages")
    sub.add_parser("detect", help="Find supported apps without launching them")
    check = sub.add_parser("check", help="Check a bridge handshake and declared read-only status")
    check.add_argument("bridge_id")
    add = sub.add_parser("add", help="Explicitly register one bridge with Codex")
    add.add_argument("bridge_id")
    new = sub.add_parser("new-bridge", help="Create a separate bridge script and manifest")
    new.add_argument("bridge_id")
    new.add_argument("name")
    args = parser.parse_args()
    try:
        if args.action == "paths":
            print(json.dumps({"data": str(DATA_DIR), "settings": str(SETTINGS_FILE), "codex_config": str(CODEX_CONFIG)}, indent=2))
        elif args.action == "init":
            SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
            with SETTINGS_FILE.open("x", encoding="utf-8") as stream:
                stream.write((REPO_ROOT / "settings.example.json").read_text(encoding="utf-8"))
            print("Created fresh settings: " + str(SETTINGS_FILE))
        elif args.action == "bridges":
            from .core.catalog import available_bridges
            for bridge in available_bridges():
                print(bridge.id + ": " + bridge.name)
        elif args.action == "detect":
            from .core.detection import detect_all
            print(json.dumps(detect_all(), indent=2))
        elif args.action == "check":
            from .core.catalog import get_bridge
            from .core.checks import check_bridge
            result = check_bridge(get_bridge(args.bridge_id))
            print(json.dumps(result, indent=2))
            return 0 if result["mcp_ready"] else 1
        elif args.action == "add":
            from .core.catalog import register_bridge
            print(register_bridge(args.bridge_id))
        elif args.action == "new-bridge":
            from .core.scaffold import create_bridge
            print(create_bridge(args.bridge_id, args.name))
        else:
            from .ui.launch import launch_manager
            return launch_manager()
    except (OSError, ValueError) as exc:
        parser.exit(1, str(exc) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
