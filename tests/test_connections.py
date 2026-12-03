"""Synthetic detection, handshake and review-binding tests."""
from __future__ import annotations

import _isolated_profile  # Must run before any app-module import.
import asyncio
from dataclasses import replace
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from ai_bridge_manager.core import catalog, checks, detection, scaffold


class DetectionTests(unittest.TestCase):
    def test_supported_executable_is_found_without_launching(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            package = scaffold.create_bridge("example_app", "Example App", destination=folder)
            executable = folder / "example.exe"
            executable.write_bytes(b"synthetic; never executed")
            bridge = catalog.Bridge("example_app", "Example App", "", ("example",), package,
                                    detection=({"setting": "example", "patterns": [str(executable)]},))
            with patch.object(detection, "configured_path", return_value=folder / "missing"):
                result = detection.detect_bridge(bridge)
            self.assertEqual(result["found"]["example"], str(executable.resolve()))
            self.assertTrue(result["ready_to_check"])

    def test_unknown_missing_app_does_not_become_supported(self):
        with tempfile.TemporaryDirectory() as temp:
            package = scaffold.create_bridge("example_app", "Example", destination=Path(temp))
            bridge = catalog.Bridge("example_app", "Example", "", ("unknown",), package)
            with patch.object(detection, "configured_path", return_value=Path(temp) / "missing"):
                self.assertEqual(detection.detect_bridge(bridge)["missing"], ["unknown"])

    def test_private_plugins_can_import_separate_private_helpers(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            first = scaffold.create_bridge("fixture_first", "First", destination=folder)
            second = scaffold.create_bridge("fixture_second", "Second", destination=folder)
            (second / "helper.py").write_text("ANSWER = 42\n")
            (first / "bridge.py").write_text("from ..fixture_second.helper import ANSWER\n")
            with patch.object(catalog, "LOCAL_BRIDGES_DIR", folder):
                self.assertEqual(catalog.load_bridge("fixture_first").ANSWER, 42)
            for name in list(sys.modules):
                if name.startswith(("ai_bridge_manager.bridges.fixture_first", "ai_bridge_manager.bridges.fixture_second")):
                    del sys.modules[name]



class CheckTests(unittest.TestCase):
    def test_handshake_returns_tools_and_only_declared_status(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            package = scaffold.create_bridge("example_app", "Example", destination=folder)
            with patch.object(checks, "CHECKS_DIR", folder / "checks"):
                result = asyncio.run(checks.probe([sys.executable, str(package / "bridge.py")],
                                                 status_tool="connection_status"))
            self.assertTrue(result["mcp_ready"])
            self.assertTrue(result["status_checked"])
            self.assertEqual([item["name"] for item in result["tools"]], ["connection_status"])

    def test_failed_or_changed_check_cannot_register(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            package = scaffold.create_bridge("example_app", "Example", destination=folder)
            bridge = catalog.Bridge("example_app", "Example", "", (), package)
            with patch.object(checks, "CHECKS_DIR", folder), patch.object(checks, "settings", return_value={}):
                with self.assertRaises(ValueError):
                    checks.require_current_check(bridge)
                import time
                record = {"id": bridge.id, "mcp_ready": True, "checked_at": time.time(),
                          "fingerprint": checks.fingerprint(bridge)}
                (folder / "example_app.json").write_text(json.dumps(record))
                self.assertTrue(checks.require_current_check(bridge)["mcp_ready"])
                (package / "operations.py").write_text("# new helper after review\n")
                with self.assertRaises(ValueError):
                    checks.require_current_check(bridge)
                record["fingerprint"] = checks.fingerprint(bridge)
                (folder / "example_app.json").write_text(json.dumps(record))
                (package / "bridge.py").write_text("# changed after review\n")
                with self.assertRaises(ValueError):
                    checks.require_current_check(bridge)

    def test_slow_app_status_does_not_erase_a_successful_handshake(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            package = scaffold.create_bridge("slow_app", "Slow App", destination=folder)
            script = package / "bridge.py"
            text = script.read_text()
            text = text.replace('if __name__ == "__main__":',
                '@mcp.tool()\nasync def slow_status() -> dict:\n    import asyncio\n    await asyncio.sleep(30)\n    return {"ok": True}\n\nif __name__ == "__main__":')
            script.write_text(text)
            with patch.object(checks, "CHECKS_DIR", folder / "checks"):
                result = asyncio.run(checks.probe([sys.executable, str(script)],status_tool="slow_status",
                                                 timeout=10,status_timeout=0.1))
            self.assertTrue(result["mcp_ready"])
            self.assertTrue(result["status_error"])
            self.assertFalse(result["status_checked"])

    def test_handshake_failure_is_bounded(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(checks, "CHECKS_DIR", Path(temp)):
            result = asyncio.run(checks.probe([sys.executable, "-c", "raise SystemExit(2)"], timeout=5))
            self.assertFalse(result["mcp_ready"])
            self.assertIn("error", result)


class StableProfileTests(unittest.TestCase):
    def test_default_profile_does_not_depend_on_parent_appdata_redirection(self):
        import subprocess
        env = dict(os.environ)
        env.pop("AI_BRIDGE_DATA_DIR", None)
        env["LOCALAPPDATA"] = "C:/Synthetic/Redirected/Cache"
        result = subprocess.check_output([sys.executable, "-c",
            "from ai_bridge_manager.core.paths import DATA_DIR; print(DATA_DIR)"],env=env,text=True)
        self.assertEqual(Path(result.strip()),(Path.home()/".ai-bridge-manager").resolve())
