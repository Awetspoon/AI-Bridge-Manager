"""Short in-app guidance, loaded from the same documentation shipped to friends."""
import tkinter as tk
from tkinter import scrolledtext, ttk
from ..core.paths import REPO_ROOT
from .branding import window_icon


def show_help(parent):
    window = tk.Toplevel(parent)
    window.title("AI Bridge Manager - How to")
    window.geometry("820x680")
    window.minsize(640, 460)
    window_icon(window)
    text = scrolledtext.ScrolledText(window, wrap="word", padx=22, pady=22, font=("Segoe UI", 11))
    text.pack(fill="both", expand=True)
    try:
        guide = (REPO_ROOT / "docs" / "HOW_TO.md").read_text(encoding="utf-8")
    except OSError:
        guide = "The guide could not be loaded. Extract the complete release ZIP, including its _internal folder."
    text.insert("1.0", guide)
    text.configure(state="disabled")
    ttk.Button(window, text="Close", command=window.destroy).pack(pady=8)
