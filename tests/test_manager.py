"""Synthetic configuration and proxy tests; never access real user settings."""
from __future__ import annotations

import _isolated_profile  # Must run before any app-module import.

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib
import unittest
from unittest.mock import patch

from ai_bridge_manager.core import catalog, paths, scaffold, store


class RegistryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for key, value in {"CONFIG": self.root / "config.toml", "REGISTRY": self.root / "bridges.json",
                           "ROLLBACK": self.root / "rollback.toml", "SESSIONS": self.root / "sessions"}.items():
            p = patch.object(store, key, value)
            p.start()
            self.addCleanup(p.stop)

    def make_config(self):
        original = '''# Synthetic settings, including multiline launch arguments.
model = "example-model"
[mcp_servers.example]
command = "python"
args = [
  "-u",
  "example.py",
]
cwd = "C:/Example Workspace"
env_vars = ["EXAMPLE_VARIABLE"]
tool_timeout_sec = 45
[mcp_servers.example.env]
FIXTURE = "synthetic"
[mcp_servers.other]
command = "python"
args = ["other.py"]
[mcp_servers.remote]
url = "https://example.invalid/mcp"
[mcp_servers.node_repl]
command = "node"
args = ["internal-helper.js"]
'''
        store.CONFIG.write_text(original, encoding="utf-8")
        return original

    def test_fresh_registry_has_no_files_or_connections(self):
        self.assertEqual(store.discover(), {"version": 1, "bridges": []})
        self.assertEqual(list(self.root.iterdir()), [])

    def test_discovery_skips_http_and_does_not_copy_environment(self):
        self.make_config()
        data = store.discover()
        self.assertEqual([x["id"] for x in data["bridges"]], ["example", "other"])
        self.assertNotIn("env", data["bridges"][0])
        self.assertFalse(data["bridges"][0]["managed"])

    def test_manage_preserves_unrelated_settings_and_multiline_args(self):
        original = self.make_config()
        store.install_proxy("example")
        actual = tomllib.loads(store.CONFIG.read_text(encoding="utf-8"))
        expected = tomllib.loads(original)
        expected["mcp_servers"]["example"]["command"] = store.console_python()
        expected["mcp_servers"]["example"]["args"] = store._proxy_args("example")
        self.assertEqual(actual, expected)
        self.assertIn("# Synthetic settings", store.CONFIG.read_text())
        self.assertEqual(store.ROLLBACK.read_text(), original)
        self.assertEqual(store.get_bridge("example")["args"], ["-u", "example.py"])
        self.assertTrue(store.get_bridge("example")["managed"])

    def test_toggle_only_managed_connections_and_idempotency(self):
        self.make_config()
        store.install_proxy("example")
        self.assertEqual(store.set_enabled(["example", "other"], False), 1)
        self.assertFalse(store.get_bridge("example")["enabled"])
        self.assertTrue(store.get_bridge("other")["enabled"])
        self.assertEqual(store.set_enabled(["example"], False), 0)
        before = store.CONFIG.read_bytes()
        self.assertEqual(store.install_proxy("example"), "Already managed")
        self.assertEqual(store.CONFIG.read_bytes(), before)

    def test_register_into_missing_config_and_no_duplicate(self):
        message = store.register_local_bridge(bridge_id="demo", name="Demo", command=sys.executable,
                                              args=["-m", "example"], cwd=str(self.root))
        self.assertIn("Bridge added", message)
        config = tomllib.loads(store.CONFIG.read_text())
        self.assertEqual(config["mcp_servers"]["demo"]["cwd"], str(self.root))
        self.assertEqual(len(store.load()["bridges"]), 1)
        store.register_local_bridge(bridge_id="demo", name="Demo", command=sys.executable, args=[])
        self.assertEqual(len(store.load()["bridges"]), 1)

    def test_registry_write_failure_restores_original_config(self):
        original = self.make_config()
        store.discover()
        before = store.REGISTRY.read_bytes()
        with patch.object(store, "save", side_effect=OSError("synthetic disk failure")):
            with self.assertRaises(OSError):
                store.install_proxy("example")
        self.assertEqual(store.CONFIG.read_text(), original)
        self.assertEqual(store.REGISTRY.read_bytes(), before)
        self.assertFalse(store.ROLLBACK.exists())

    def test_bad_config_fails_without_overwriting_it(self):
        store.CONFIG.write_text("[broken", encoding="utf-8")
        with self.assertRaises(ValueError):
            store.discover()
        self.assertEqual(store.CONFIG.read_text(), "[broken")
        self.assertFalse(store.REGISTRY.exists())


class CatalogAndSettingsTests(unittest.TestCase):
    def test_fresh_catalog_contains_no_app_adapters(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(catalog, "LOCAL_BRIDGES_DIR", Path(temp)):
            self.assertEqual(catalog.available_bridges(), [])
        self.assertEqual(list((paths.REPO_ROOT / "ai_bridge_manager" / "bridges").glob("*/bridge.json")), [])

    def test_scaffold_rejects_shared_repository_destination(self):
        with self.assertRaises(ValueError):
            scaffold.create_bridge("private_fixture", "Private fixture", destination=paths.REPO_ROOT / "ai_bridge_manager" / "bridges")

    def test_new_script_is_discovered_without_a_core_edit(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            created = scaffold.create_bridge("my_app", "My App", destination=folder)
            with patch.object(catalog, "LOCAL_BRIDGES_DIR", folder):
                found = catalog.available_bridges()
            self.assertEqual([x.id for x in found], ["my_app"])
            compile((created / "bridge.py").read_text(), "bridge.py", "exec")
            with self.assertRaises(FileExistsError):
                scaffold.create_bridge("my_app", "Replacement", destination=folder)

    def test_invalid_scaffold_id_cannot_escape_folder(self):
        with self.assertRaises(ValueError):
            scaffold.create_bridge("../escape", "Bad bridge")

    def test_empty_and_explicit_source_roots(self):
        with tempfile.TemporaryDirectory() as temp:
            local = Path(temp) / "settings.json"
            with patch.object(paths, "SETTINGS_FILE", local):
                self.assertEqual(paths.source_roots(), [])
                self.assertNotEqual(paths.configured_path("missing"), Path.cwd())
                local.write_text(json.dumps({"source_roots": [temp]}))
                self.assertEqual(paths.source_roots(), [Path(temp).resolve()])
                local.write_text(json.dumps({"source_roots": ["relative"]}))
                with self.assertRaises(ValueError):
                    paths.source_roots()

    def test_command_line_init_creates_only_fresh_settings(self):
        with tempfile.TemporaryDirectory() as temp:
            env = {**os.environ, "AI_BRIDGE_DATA_DIR": temp,
                   "AI_BRIDGE_SETTINGS": str(Path(temp) / "settings.json"),
                   "AI_BRIDGE_CODEX_CONFIG": str(Path(temp) / "codex.toml")}
            result = subprocess.run([sys.executable, "-m", "ai_bridge_manager", "init"],
                                    env=env, capture_output=True, text=True, timeout=20)
            self.assertEqual(result.returncode, 0, result.stderr)
            value = json.loads((Path(temp) / "settings.json").read_text())
            self.assertEqual(value["source_roots"], [])
            self.assertTrue(all(not x for x in value["paths"].values()))
            self.assertFalse((Path(temp) / "codex.toml").exists())


class ProxyTests(unittest.TestCase):
    def test_real_stdio_gate_allows_discovery_blocks_calls_then_reconnects(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            child = folder / "synthetic_server.py"
            child.write_text('''import json, os, sys
for raw in sys.stdin:
    request = json.loads(raw)
    if "id" in request:
        print(json.dumps({"jsonrpc":"2.0", "id":request["id"], "result":{"method":request["method"], "cwd":os.getcwd(), "marker":os.environ.get("BRIDGE_TEST_MARKER")}}), flush=True)
''', encoding="utf-8")
            state = {"version": 1, "bridges": [{"id": "synthetic", "name": "Synthetic fixture", "command": sys.executable,
                     "args": [str(child)], "managed": True, "enabled": False}]}
            registry = folder / "bridges.json"
            registry.write_text(json.dumps(state), encoding="utf-8")
            env = {**os.environ, "BRIDGE_TEST_MARKER": "synthetic-value", "AI_BRIDGE_SMOKE_TEST": "1"}
            request = [sys.executable, str(paths.REPO_ROOT / "proxy.py"), "synthetic", temp, str(folder / "settings.json")]
            proc = subprocess.Popen(request, cwd=folder, env=env, stdin=subprocess.PIPE,
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            try:
                def exchange(method, ident):
                    proc.stdin.write(json.dumps({"jsonrpc": "2.0", "id": ident, "method": method}) + "\n")
                    proc.stdin.flush()
                    # A bounded helper thread prevents a broken proxy hanging the test.
                    import queue, threading
                    output = queue.Queue()
                    threading.Thread(target=lambda: output.put(proc.stdout.readline()), daemon=True).start()
                    return json.loads(output.get(timeout=15))
                self.assertIn("result", exchange("tools/list", 1))
                self.assertEqual(exchange("tools/call", 2)["error"]["code"], -32000)
                state["bridges"][0]["enabled"] = True
                registry.write_text(json.dumps(state), encoding="utf-8")
                result = exchange("tools/call", 3)["result"]
                self.assertEqual(result["marker"], "synthetic-value")
                self.assertEqual(Path(result["cwd"]), folder)
                proc.stdin.close()
                self.assertEqual(proc.wait(timeout=10), 0)
                self.assertFalse(list((folder / "sessions").glob("*.json")))
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait(timeout=5)
                for stream in (proc.stdin, proc.stdout, proc.stderr):
                    stream.close()


if __name__ == "__main__":
    unittest.main()
