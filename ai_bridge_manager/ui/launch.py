"""Make fatal GUI startup failures visible and keep diagnostics private."""
from __future__ import annotations

from datetime import datetime
import traceback
from ..core.paths import DATA_DIR


def _show_error(message: str) -> None:
    import tkinter as tk
    from tkinter import messagebox
    root = None
    try:
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror("AI Bridge Manager - startup problem", message, parent=root)
    except Exception:
        import os
        if os.name == "nt":
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, message, "AI Bridge Manager", 0x10)
    finally:
        if root is not None:
            try:
                root.destroy()
            except tk.TclError:
                pass


def launch_manager(factory=None) -> int:
    try:
        if factory is None:
            from .manager import BridgeManager
            factory = BridgeManager
        factory().mainloop()
        return 0
    except Exception:
        log = DATA_DIR / "logs" / "startup.log"
        try:
            log.parent.mkdir(parents=True, exist_ok=True)
            with log.open("a", encoding="utf-8") as stream:
                stream.write("\n" + datetime.now().isoformat() + "\n" + traceback.format_exc())
            detail = "Details were saved in your private profile:\n" + str(log)
        except OSError:
            detail = "The startup log could not be saved. Check access to your private profile folder."
        _show_error("AI Bridge Manager could not open.\n\n" + detail +
                    "\n\nYour private bridge files are stored separately from the program.")
        return 1
