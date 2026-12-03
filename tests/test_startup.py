"""Startup resilience with disposable profiles and synthetic bridge packages."""
import _isolated_profile  # Must precede all application imports.

from contextlib import ExitStack
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from ai_bridge_manager.core import catalog, scaffold, store
from ai_bridge_manager.ui import launch
from ai_bridge_manager.ui.manager import BridgeManager


class CatalogRecoveryTests(unittest.TestCase):
    def test_bad_manifests_do_not_hide_a_healthy_private_package(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            scaffold.create_bridge("healthy_fixture", "Healthy fixture", destination=root)
            broken = scaffold.create_bridge("broken_fixture", "Broken fixture", destination=root)
            empty = scaffold.create_bridge("empty_fixture", "Empty fixture", destination=root)
            (broken / "bridge.json").write_text("{broken", encoding="utf-8")
            (empty / "bridge.json").write_text("null", encoding="utf-8")
            with patch.object(catalog, "LOCAL_BRIDGES_DIR", root):
                bridges, issues = catalog.scan_bridges()
            self.assertEqual([bridge.id for bridge in bridges], ["healthy_fixture"])
            self.assertEqual(len(issues), 2)
            self.assertEqual((broken / "bridge.json").read_text(), "{broken")

    def test_inaccessible_catalog_is_reported(self):
        with tempfile.TemporaryDirectory() as temp:
            file = Path(temp) / "not_a_directory"
            file.write_text("synthetic", encoding="utf-8")
            with patch.object(catalog, "LOCAL_BRIDGES_DIR", file):
                bridges, issues = catalog.scan_bridges()
            self.assertEqual(bridges, [])
            self.assertEqual(len(issues), 1)


class WindowRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.root = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.config = self.root / "codex.toml"
        self.registry = self.root / "bridges.json"
        self.packages = self.root / "bridges"
        self.stack.enter_context(patch.object(store, "CONFIG", self.config))
        self.stack.enter_context(patch.object(store, "REGISTRY", self.registry))
        self.stack.enter_context(patch.object(catalog, "LOCAL_BRIDGES_DIR", self.packages))

    def open_manager(self):
        app = BridgeManager()
        app.withdraw()
        self.addCleanup(app.destroy)
        app.update()
        return app

    def test_window_opens_with_bad_bridge_and_recovers_on_refresh(self):
        package = scaffold.create_bridge("repair_fixture", "Repair fixture", destination=self.packages)
        manifest = package / "bridge.json"
        original = manifest.read_bytes()
        manifest.write_text("{invalid", encoding="utf-8")
        app = self.open_manager()
        self.assertTrue(app.winfo_exists())
        self.assertIn("repair_fixture", app.warning.cget("text"))
        self.assertFalse(app.how_to_button.instate(["disabled"]))
        manifest.write_bytes(original)
        app._refresh()
        self.assertEqual([bridge.id for bridge in app.catalog], ["repair_fixture"])
        self.assertEqual(app.warning.cget("text"), "")
        self.assertFalse(app.add_button.instate(["disabled"]))

    def test_bad_client_config_does_not_stop_manager_opening(self):
        self.config.write_text("[broken", encoding="utf-8")
        app = self.open_manager()
        self.assertIn("Connections could not be loaded", app.warning.cget("text"))
        self.assertEqual(self.config.read_text(), "[broken")
        self.config.write_text("", encoding="utf-8")
        app._refresh()
        self.assertEqual(app.warning.cget("text"), "")
        self.config.write_text('mcp_servers = "invalid"', encoding="utf-8")
        app._refresh()
        self.assertIn("server table", app.warning.cget("text"))

    def test_bad_registry_is_visible_and_never_replaced(self):
        original = json.dumps({"bridges": ["invalid record"]})
        self.registry.write_text(original, encoding="utf-8")
        app = self.open_manager()
        self.assertIn("Invalid connection record", app.warning.cget("text"))
        self.assertEqual(self.registry.read_text(), original)


class FatalStartupTests(unittest.TestCase):
    def test_unexpected_startup_error_is_logged_only_in_private_profile(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            def fail():
                raise RuntimeError("synthetic startup failure")
            with patch.object(launch, "DATA_DIR", root), patch.object(launch, "_show_error") as show:
                self.assertEqual(launch.launch_manager(fail), 1)
            self.assertIn("synthetic startup failure", (root / "logs/startup.log").read_text())
            self.assertIn(str(root / "logs/startup.log"), show.call_args.args[0])
            self.assertFalse((root / "bridges.json").exists())


if __name__ == "__main__":
    unittest.main()
