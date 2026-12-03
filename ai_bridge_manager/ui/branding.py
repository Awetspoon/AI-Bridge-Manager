"""Shared product identity for the native window and its dialogs."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from .. import __version__
from ..core.paths import REPO_ROOT

NAME = "AI Bridge Manager"
BACKGROUND = "#f3f6fa"
INK = "#16283d"
MUTED = "#52647b"
ACCENT = "#006d66"
ASSETS = REPO_ROOT / "assets" / "brand"


def window_icon(window):
    """Brand assets are cosmetic; a missing image must not block startup."""
    try:
        image = tk.PhotoImage(master=window, file=str(ASSETS / "bridge-mark.png"))
        window.iconphoto(True, image)
        window._brand_images = [image]
        return image
    except (OSError, tk.TclError):
        return None


def theme(window):
    style = ttk.Style(window)
    if "clam" in style.theme_names():
        style.theme_use("clam")
    style.configure(".", font=("Segoe UI", 10), foreground=INK)
    style.configure("TButton", padding=(12, 7))
    style.configure("TCombobox", padding=5)
    style.configure("Main.TFrame", background=BACKGROUND)
    style.configure("App.TFrame", background="white")
    style.configure("Header.TLabel", background=BACKGROUND, foreground=INK, font=("Segoe UI", 22, "bold"))
    style.configure("Hint.TLabel", background=BACKGROUND, foreground=MUTED, font=("Segoe UI", 10))
    style.configure("Name.TLabel", background="white", foreground=INK, font=("Segoe UI", 11, "bold"))
    style.configure("Status.TLabel", background="white", foreground=MUTED, font=("Segoe UI", 10))
    style.configure("Help.TButton", background=ACCENT, foreground="white", font=("Segoe UI", 11, "bold"), padding=(20, 13))
    style.map("Help.TButton", background=[("active", "#005c56"), ("pressed", "#004d48")], foreground=[("disabled", "#c7d8d6")])
    style.configure("Warning.TLabel", background="#fff2d7", foreground="#754900", padding=12)
    return window_icon(window)


def subtitle():
    return "Your app connections, under your control.  |  v" + __version__
