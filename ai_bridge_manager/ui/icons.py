"""Extract an executable's own Windows icon into a small local PNG."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def create_icon(program: str, output: str) -> bool:
    exe = Path(program)
    png = Path(output)
    if not exe.is_file() or not exe.suffix.lower() == ".exe":
        return False
    png.parent.mkdir(parents=True, exist_ok=True)
    def psquote(value: str) -> str:
        return "'" + value.replace("'", "''") + "'"
    script = (
        "$ErrorActionPreference='Stop';"
        "Add-Type -AssemblyName System.Drawing;"
        "$ico=[System.Drawing.Icon]::ExtractAssociatedIcon(" + psquote(str(exe)) + ");"
        "if($null -eq $ico){throw 'Icon unavailable'};"
        "$bmp=$ico.ToBitmap();"
        "$bmp.Save(" + psquote(str(png)) + ",[System.Drawing.Imaging.ImageFormat]::Png);"
        "$bmp.Dispose();$ico.Dispose();"
    )
    try:
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-Command", script],
            capture_output=True, text=True, timeout=12,
        )
        return result.returncode == 0 and png.is_file() and png.stat().st_size > 0
    except (OSError, subprocess.TimeoutExpired):
        return False


if __name__ == "__main__":
    if len(sys.argv) != 3 or not create_icon(sys.argv[1], sys.argv[2]):
        raise SystemExit("Could not extract Windows icon")
    print("Icon created")
