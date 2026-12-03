"""Adapter checks with temporary original fixtures; no external app is launched."""
from __future__ import annotations

import _isolated_profile  # Must run before any app-module import.

import importlib
import json
from pathlib import Path
import tempfile
import sys
import unittest
from unittest.mock import patch

from ai_bridge_manager.core import catalog, scaffold, workspaces


class WorkspaceTests(unittest.TestCase):
    def test_source_roots_and_escape_rejection(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "allowed"
            source.mkdir()
            file = source / "original.txt"
            file.write_text("synthetic source")
            with patch.object(workspaces, "SOURCE_ROOTS", [source]):
                self.assertEqual(workspaces.source_path(str(file)), file.resolve())
                with self.assertRaises(ValueError):
                    workspaces.source_path(str(root))
            with self.assertRaises(ValueError):
                workspaces.beneath(root / ".." / "escape", root)

    def test_editable_copy_excludes_saves_and_git(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "original"
            source.mkdir()
            (source / ".git").mkdir()
            (source / ".git" / "config").write_text("private")
            (source / "main.cpp").write_text("int main() { return 0; }")
            (source / "player.sav").write_bytes(b"synthetic save")
            with patch.object(workspaces, "ROOT", root):
                workspaces.copy_project(source, root / "copy")
            self.assertEqual((root / "copy" / "main.cpp").read_text(), (source / "main.cpp").read_text())
            self.assertFalse((root / "copy" / "player.sav").exists())
            self.assertFalse((root / "copy" / ".git").exists())


class SchemaTests(unittest.IsolatedAsyncioTestCase):
    async def test_generated_bridge_responds_over_stdio(self):
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client
        with tempfile.TemporaryDirectory() as temp:
            folder = scaffold.create_bridge("fixture_app", "Fixture App", destination=Path(temp))
            server = StdioServerParameters(command=sys.executable, args=["-u", str(folder / "bridge.py")])
            import asyncio
            async with asyncio.timeout(25):
                async with stdio_client(server) as (read, write):
                    async with ClientSession(read, write) as session:
                        await session.initialize()
                        tools = await session.list_tools()
                        self.assertEqual([tool.name for tool in tools.tools], ["connection_status"])
                        result = await session.call_tool("connection_status", {})
                        self.assertFalse(result.isError)
                        self.assertIn('"template"', result.content[0].text)



if __name__ == "__main__":
    unittest.main()
