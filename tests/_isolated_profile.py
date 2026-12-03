"""Always isolate test profiles before importing application modules."""
import atexit
import os
from pathlib import Path
import tempfile

_profile = tempfile.TemporaryDirectory(prefix="ai-bridge-manager-tests-")
atexit.register(_profile.cleanup)
_root = Path(_profile.name)
os.environ["AI_BRIDGE_DATA_DIR"] = str(_root)
os.environ["AI_BRIDGE_SETTINGS"] = str(_root / "settings.json")
os.environ["AI_BRIDGE_CODEX_CONFIG"] = str(_root / "codex.toml")
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
