"""Local stdio MCP gate: keeps Codex session alive while blocking disabled bridge calls.

Only managed bridges are launched here. No listening network port is opened.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

from .store import ID_PATTERN, SESSIONS, get_bridge

PASS_WHEN_DISABLED = {
    "initialize", "ping", "tools/list", "resources/list",
    "resources/templates/list", "prompts/list",
}


def main() -> int:
    if len(sys.argv) != 2:
        print("Expected managed bridge id", file=sys.stderr)
        return 2
    bridge_id = sys.argv[1]
    if not ID_PATTERN.fullmatch(bridge_id):
        print("Invalid bridge ID", file=sys.stderr)
        return 2
    bridge = get_bridge(bridge_id)
    if not bridge or not bridge.get("managed"):
        print("Bridge not registered as managed", file=sys.stderr)
        return 2
    original = [bridge.get("command", "")] + bridge.get("args", [])
    resolved = shutil.which(original[0]) if original[0] else None
    if not resolved or not Path(resolved).is_file():
        print("Original MCP server executable unavailable", file=sys.stderr)
        return 2
    original[0] = resolved

    try:
        child = subprocess.Popen(
            original,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=sys.stderr,
            bufsize=0,
            cwd=bridge.get("cwd") or None,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
    except OSError as exc:
        print(f"Cannot launch original MCP server: {exc}", file=sys.stderr)
        return 2

    SESSIONS.mkdir(parents=True, exist_ok=True)
    if os.environ.get("AI_BRIDGE_SMOKE_TEST") != "1":
        (SESSIONS / f"{bridge_id}-activated.flag").touch(exist_ok=True)
    session = SESSIONS / f"{bridge_id}-{os.getpid()}.json"
    alive = threading.Event()
    alive.set()
    output_lock = threading.Lock()

    def heartbeat() -> None:
        while alive.is_set():
            try:
                payload = {"pid": os.getpid(), "child_pid": child.pid, "time": time.time()}
                # Per-session files have a unique PID, avoiding cross-session collisions.
                session.write_text(json.dumps(payload), encoding="utf-8")
            except OSError:
                pass
            time.sleep(2.0)

    def relay_output() -> None:
        try:
            assert child.stdout is not None
            for line in iter(child.stdout.readline, b""):
                with output_lock:
                    sys.stdout.buffer.write(line)
                    sys.stdout.buffer.flush()
        except (OSError, BrokenPipeError):
            pass

    def deny(raw: bytes) -> bytes | None:
        try:
            request = json.loads(raw)
        except (ValueError, UnicodeDecodeError):
            return None
        if not isinstance(request, dict):
            return None
        method = request.get("method")
        if not isinstance(method, str):
            return None
        if method in PASS_WHEN_DISABLED or method.startswith("notifications/"):
            return None
        state = get_bridge(bridge_id)
        if state and state.get("enabled", False):
            return None
        if "id" not in request:
            return b""  # Silently drop an unsafe notification.
        return (json.dumps({
            "jsonrpc": "2.0", "id": request["id"],
            "error": {
                "code": -32000,
                "message": "This app bridge is disconnected in AI Bridge Manager. Reconnect it to use its tools.",
            }
        }, separators=(",", ":")) + "\n").encode("utf-8")

    threading.Thread(target=heartbeat, daemon=True).start()
    threading.Thread(target=relay_output, daemon=True).start()
    try:
        assert child.stdin is not None
        for raw in sys.stdin.buffer:
            blocked = deny(raw)
            if blocked == b"":
                continue
            if blocked is not None:
                with output_lock:
                    sys.stdout.buffer.write(blocked)
                    sys.stdout.buffer.flush()
                continue
            child.stdin.write(raw)
            child.stdin.flush()
    except (OSError, BrokenPipeError):
        pass
    finally:
        alive.clear()
        try:
            if child.stdin:
                child.stdin.close()
            child.wait(timeout=2)
        except (OSError, subprocess.TimeoutExpired):
            child.terminate()
            try:
                child.wait(timeout=2)
            except (OSError, subprocess.TimeoutExpired):
                child.kill()
        try:
            session.unlink(missing_ok=True)
        except OSError:
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
