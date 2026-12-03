"""Check the Git source set for obvious private state and credential material."""
from __future__ import annotations

import argparse
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
PRIVATE_PARTS = {".venv", ".local", "sessions", "workspaces", "transfers", "backups", "logs", ".codex", ".agents"}
PRIVATE_FILES = {"bridges.json", "settings.json", "config.toml", "auth.json", "codex-config-rollback.toml"}
SENSITIVE = [
    re.compile(rb"sk-[A-Za-z0-9_-]{24,}"),
    re.compile(rb"gh[pousr]_[A-Za-z0-9]{24,}"),
    re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(rb"Bearer [A-Za-z0-9+/=_-]{24,}"),
]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--private-marker", action="append", default=[], help="Additional private string to reject")
    args = parser.parse_args()
    output = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
    names = [name.decode("utf-8") for name in output.split(b"\0") if name]
    if not names:
        parser.exit(1, "No staged/tracked source files to inspect\n")
    issues = []
    for name in names:
        path = Path(name)
        lower_parts = {part.lower() for part in path.parts}
        if lower_parts & PRIVATE_PARTS or path.name.lower() in PRIVATE_FILES or path.name.startswith(".env"):
            issues.append(name + ": private state filename")
        if name.startswith("ai_bridge_manager/bridges/") and name != "ai_bridge_manager/bridges/__init__.py":
            issues.append(name + ": app-specific adapter in shared source")
        content = (ROOT / path).read_bytes()
        if any(pattern.search(content) for pattern in SENSITIVE):
            issues.append(name + ": possible credential material")
        folded = content.lower()
        if any(marker.encode("utf-8").lower() in folded for marker in args.private_marker if marker):
            issues.append(name + ": private marker found")
    for issue in issues:
        print(issue)
    print(f"Inspected {len(names)} source files; {len(issues)} findings.")
    return 1 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
