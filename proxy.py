"""Stable absolute-path entry point; preserves the server's working directory."""
import os
import sys

if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit("Expected bridge ID, local data folder, and settings file")
    bridge_id, data_dir, settings_file = sys.argv[1:]
    os.environ["AI_BRIDGE_DATA_DIR"] = data_dir
    os.environ["AI_BRIDGE_SETTINGS"] = settings_file
    sys.argv = [sys.argv[0], bridge_id]
    from ai_bridge_manager.core.proxy import main
    raise SystemExit(main())
