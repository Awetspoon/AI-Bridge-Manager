"""Windows entry point shared by the GUI and its stdio worker."""
from __future__ import annotations
import os
import sys


def main() -> int:
    if len(sys.argv) > 1 and sys.argv[1] == "proxy":
        if len(sys.argv) != 5:
            raise SystemExit("Expected proxy ID, data folder, and settings file")
        bridge_id, data, settings = sys.argv[2:]
        os.environ["AI_BRIDGE_DATA_DIR"] = data
        os.environ["AI_BRIDGE_SETTINGS"] = settings
        sys.argv = [sys.argv[0], bridge_id]
        from ai_bridge_manager.core.proxy import main as proxy_main
        return proxy_main()
    if len(sys.argv) > 1 and sys.argv[1] == "serve":
        if len(sys.argv) != 3:
            raise SystemExit("Expected one bridge ID")
        from ai_bridge_manager.core.catalog import load_bridge
        module = load_bridge(sys.argv[2])
        if hasattr(module, "mcp"):
            module.mcp.run(transport="stdio")
        else:
            module.main()
        return 0
    from ai_bridge_manager.__main__ import main as cli_main
    return cli_main()


if __name__ == "__main__":
    import multiprocessing
    multiprocessing.freeze_support()
    raise SystemExit(main())
