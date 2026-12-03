# Windows GUI and stdio worker share one dependency folder.
from pathlib import Path
from PyInstaller.utils.hooks import collect_submodules
root = Path(SPECPATH).parent
icon = root / "assets" / "brand" / "bridge-mark.ico"
datas = [(str(root / "settings.example.json"), "."),
         (str(root / "docs" / "HOW_TO.md"), "docs"),
         (str(root / "assets" / "brand"), "assets/brand")]
hidden = collect_submodules("ai_bridge_manager") + [
    "configparser", "wave", "http.server", "urllib.request", "struct", "socket",
    "math", "ctypes", "xml.etree.ElementTree", "zipfile", "sqlite3",
]

a = Analysis([str(root / "desktop.py")], pathex=[str(root)], binaries=[], datas=datas,
             hiddenimports=hidden, hookspath=[], runtime_hooks=[], excludes=["pytest", "unittest"])
pyz = PYZ(a.pure)
gui = EXE(pyz, a.scripts, [], exclude_binaries=True, name="AI Bridge Manager",
          console=False, debug=False, strip=False, upx=False, icon=str(icon))
worker = EXE(pyz, a.scripts, [], exclude_binaries=True, name="AI Bridge Worker",
             console=True, debug=False, strip=False, upx=False, icon=str(icon))
collect = COLLECT(gui, worker, a.binaries, a.datas, strip=False, upx=False, name="AI Bridge Manager")
