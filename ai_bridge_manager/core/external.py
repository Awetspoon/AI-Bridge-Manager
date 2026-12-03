"""Relay stdio to an explicitly configured, separately installed MCP server."""
from __future__ import annotations
import json
import os
from pathlib import Path
import subprocess
import sys


def run(configuration: Path) -> int:
    data = json.loads(configuration.read_text(encoding="utf-8"))
    command, args = data.get("command"), data.get("args", [])
    if not isinstance(command, str) or not Path(command).is_file() or not isinstance(args, list) or not all(isinstance(x, str) for x in args):
        raise ValueError("The external bridge launch settings are invalid")
    environment = {**os.environ, **data.get("env", {})}
    child = subprocess.Popen([command, *args], stdin=sys.stdin.buffer, stdout=sys.stdout.buffer,
                             stderr=sys.stderr, cwd=data.get("cwd") or None, env=environment,
                             creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
    try:
        return child.wait()
    finally:
        if child.poll() is None:
            child.terminate()
            try:
                child.wait(timeout=3)
            except subprocess.TimeoutExpired:
                child.kill()
