"""Branded native control panel for each user's private app bridges."""
from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

from ..core.store import discover, is_live, load, set_enabled
from ..core.catalog import available_bridges, scan_bridges
from . import branding
from .review import BridgeReview
from .help import show_help

try:
    from PIL import Image, ImageTk
except ImportError:
    Image = ImageTk = None


class BridgeManager(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title(branding.NAME)
        self.geometry("1000x720")
        self.minsize(780, 540)
        self.configure(bg=branding.BACKGROUND)
        self.selected: dict[str, tk.BooleanVar] = {}
        self.icons: dict[str, object] = {}
        self.catalog = []
        self.catalog_issues = []
        self.connection_error = ""
        self.last_signature = None
        self._refresh_job = None
        self._scroll_job = None
        self._build()
        self._update()
        self.protocol("WM_DELETE_WINDOW", self.destroy)

    def _build(self) -> None:
        mark = branding.theme(self)
        main = ttk.Frame(self, padding=22, style="Main.TFrame")
        main.pack(fill="both", expand=True)
        main.columnconfigure(0, weight=1)
        main.rowconfigure(3, weight=1)

        header = ttk.Frame(main, style="Main.TFrame")
        header.grid(row=0, column=0, sticky="ew", pady=(0, 22))
        if mark is not None:
            self.header_mark = mark.subsample(4)
            ttk.Label(header, image=self.header_mark, background=branding.BACKGROUND).pack(side="left", padx=(0, 14))
        identity = ttk.Frame(header, style="Main.TFrame")
        identity.pack(side="left", fill="x", expand=True)
        ttk.Label(identity, text=branding.NAME, style="Header.TLabel").pack(anchor="w")
        ttk.Label(identity, text=branding.subtitle(), style="Hint.TLabel").pack(anchor="w", pady=(4, 0))
        self.how_to_button = ttk.Button(header, text="How to", style="Help.TButton", command=lambda: show_help(self))
        self.how_to_button.pack(side="right", padx=(12, 0))

        toolbar = ttk.Frame(main, style="Main.TFrame")
        toolbar.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        ttk.Button(toolbar, text="Select all", command=self._select_all).pack(side="left")
        ttk.Label(toolbar, text="Add bridge", style="Hint.TLabel").pack(side="left", padx=(18, 8))
        self.new_bridge = ttk.Combobox(toolbar, state="disabled", width=24)
        self.new_bridge.pack(side="left", padx=(0, 6))
        self.add_button = ttk.Button(toolbar, text="Review / Add", command=self._add_bridge, state="disabled")
        self.add_button.pack(side="left")
        ttk.Button(toolbar, text="Refresh", command=self._refresh).pack(side="right")

        self.warning = ttk.Label(main, text="", style="Warning.TLabel", wraplength=900)
        self.warning.grid(row=2, column=0, sticky="ew", pady=(0, 12))
        self.warning.grid_remove()

        outer = ttk.Frame(main, style="App.TFrame", padding=8)
        outer.grid(row=3, column=0, sticky="nsew")
        self.row_canvas = tk.Canvas(outer, bg="white", borderwidth=0, highlightthickness=0, yscrollincrement=24)
        scrollbar = ttk.Scrollbar(outer, orient="vertical", command=self.row_canvas.yview)
        self.row_canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.row_canvas.pack(side="left", fill="both", expand=True)
        self.rows = ttk.Frame(self.row_canvas, style="App.TFrame")
        self.rows_window = self.row_canvas.create_window((0, 0), window=self.rows, anchor="nw")
        self.rows.bind("<Configure>", lambda event: self.row_canvas.configure(scrollregion=self.row_canvas.bbox("all")))
        self.row_canvas.bind("<Configure>", lambda event: self.row_canvas.itemconfigure(self.rows_window, width=event.width))
        self.bind("<MouseWheel>", self._scroll_rows, add="+")

        buttons = ttk.Frame(main, style="Main.TFrame")
        buttons.grid(row=4, column=0, sticky="ew", pady=(14, 10))
        ttk.Button(buttons, text="Connect selected", command=lambda: self._toggle(True)).pack(side="left")
        ttk.Button(buttons, text="Disconnect selected", command=lambda: self._toggle(False)).pack(side="left", padx=6)
        ttk.Button(buttons, text="Disconnect all", command=self._disconnect_all).pack(side="right")
        actions = ttk.Frame(main, style="Main.TFrame")
        actions.grid(row=5, column=0, sticky="ew", pady=(0, 12))
        ttk.Button(actions, text="Review / check selected", command=self._manage).pack(side="left")
        self.summary = ttk.Label(actions, text="", style="Hint.TLabel")
        self.summary.pack(side="right")
        footer = ttk.Label(main, text="Disconnect blocks new bridge requests. Apps stay open.\n"
                           "Closing this window keeps your chosen connection settings.",
                           style="Hint.TLabel", wraplength=900)
        footer.grid(row=6, column=0, sticky="ew")
        main.bind("<Configure>", lambda event: (
            footer.configure(wraplength=max(300, event.width - 44)),
            self.warning.configure(wraplength=max(300, event.width - 68))))
        self._load_catalog()

    def _load_catalog(self):
        self.catalog, self.catalog_issues = scan_bridges()
        self.new_bridge.configure(values=[entry.name for entry in self.catalog],
                                  state="readonly" if self.catalog else "disabled")
        self.add_button.configure(state="normal" if self.catalog else "disabled")
        if self.catalog:
            if self.new_bridge.current() < 0:
                self.new_bridge.current(0)
        else:
            self.new_bridge.set("No private bridges yet")
        self._show_issues()

    def _show_issues(self):
        messages = []
        if self.connection_error:
            messages.append("Connections could not be loaded: " + self.connection_error)
        if self.catalog_issues:
            messages.append("Some private bridges could not be loaded. Fix their manifests, then click Refresh.\n" +
                            "\n".join(self.catalog_issues[:3]))
            if len(self.catalog_issues) > 3:
                messages.append(str(len(self.catalog_issues) - 3) + " more bridge problems.")
        self.warning.configure(text="\n".join(messages))
        if messages:
            self.warning.grid()
        else:
            self.warning.grid_remove()

    def _scroll_rows(self, event):
        canvas = self.row_canvas
        inside = (canvas.winfo_rootx() <= event.x_root < canvas.winfo_rootx() + canvas.winfo_width()
                  and canvas.winfo_rooty() <= event.y_root < canvas.winfo_rooty() + canvas.winfo_height())
        if inside and self.rows.winfo_height() > canvas.winfo_height():
            canvas.yview_scroll(-1 if event.delta > 0 else 1, "units")
            return "break"

    def _icon(self, entry: dict):
        key, filename = entry["id"], entry.get("icon", "")
        if key in self.icons:
            return self.icons[key]
        if not filename or not Path(filename).is_file() or Image is None:
            return None
        try:
            with Image.open(filename) as original:
                art = original.convert("RGBA")
            art.thumbnail((40, 40))
            self.icons[key] = ImageTk.PhotoImage(art)
            return self.icons[key]
        except (OSError, ValueError):
            return None

    def _render(self, bridges: list[dict]) -> None:
        position = self.row_canvas.yview()[0]
        for child in self.rows.winfo_children():
            child.destroy()
        if not bridges:
            ttk.Label(self.rows, text="Your connections start here", style="Name.TLabel", padding=(22, 24, 22, 8)).pack(anchor="w")
            ttk.Label(self.rows, text="Open How to above for a short request to create your first bridge.\n"
                      "Save it in your private bridge folder, then Refresh and Review / Add.\n"
                      "Existing local Codex connections also appear here.",
                      style="Status.TLabel", padding=(22, 0, 22, 24), wraplength=650).pack(anchor="w")
        for entry in bridges:
            key = entry["id"]
            selected = self.selected.setdefault(key, tk.BooleanVar(value=False))
            row = ttk.Frame(self.rows, style="App.TFrame", padding=(10, 12))
            row.pack(fill="x")
            ttk.Checkbutton(row, variable=selected).pack(side="left", padx=(2, 10))
            icon = self._icon(entry)
            if icon is not None:
                tk.Label(row, image=icon, bg="white").pack(side="left", padx=(0, 14))
            else:
                tk.Label(row, text="< >", font=("Segoe UI", 14, "bold"), width=3,
                         bg="white", fg=branding.ACCENT).pack(side="left", padx=(0, 14))
            details = ttk.Frame(row, style="App.TFrame")
            details.pack(side="left", fill="x", expand=True)
            ttk.Label(details, text=entry["name"], style="Name.TLabel").pack(anchor="w")
            if not entry.get("managed"):
                status = "Needs setup - imported from Codex"
            elif not entry.get("enabled", False):
                status = "Disconnected - AI access blocked"
            elif is_live(key):
                status = "Enabled - bridge helper active"
            else:
                status = "Enabled - waiting for your AI client to connect"
            ttk.Label(details, text=status, style="Status.TLabel").pack(anchor="w", pady=(4, 0))
            ttk.Separator(self.rows, orient="horizontal").pack(fill="x", padx=12)
        managed = sum(1 for entry in bridges if entry.get("managed"))
        enabled = sum(1 for entry in bridges if entry.get("managed") and entry.get("enabled"))
        self.summary.configure(text=f"{enabled}/{managed} bridges enabled")
        self._scroll_job = self.after_idle(lambda: self.row_canvas.yview_moveto(position))

    def _refresh(self):
        self._update(force=True)

    def _update(self, force=False) -> None:
        if force:
            self._load_catalog()
        try:
            data = discover()
        except (OSError, ValueError) as exc:
            self.connection_error = str(exc)
            self.summary.configure(text="Connections unavailable")
            self._show_issues()
        else:
            self.connection_error = ""
            self._show_issues()
            bridges = data["bridges"]
            signature = tuple((entry["id"], entry["name"], entry.get("managed"),
                               entry.get("enabled"), is_live(entry["id"])) for entry in bridges)
            if force or signature != self.last_signature:
                self._render(bridges)
                self.last_signature = signature
        if not force:
            self._refresh_job = self.after(2200, self._update)

    def destroy(self):
        for job in (self._refresh_job, self._scroll_job):
            if job is not None:
                self.after_cancel(job)
        super().destroy()

    def _selected_ids(self):
        return [key for key, flag in self.selected.items() if flag.get()]

    def _select_all(self):
        all_chosen = all(flag.get() for flag in self.selected.values())
        for flag in self.selected.values():
            flag.set(not all_chosen)

    def _toggle(self, enabled):
        ids = self._selected_ids()
        if not ids:
            messagebox.showinfo("Choose a bridge", "Tick the programs you want to change.")
            return
        try:
            managed = {entry["id"] for entry in load()["bridges"] if entry.get("managed")}
            if not managed.intersection(ids):
                messagebox.showinfo("Needs setup", "Use Review / check selected to set up a new connection.")
                return
            set_enabled(ids, enabled)
        except (OSError, ValueError) as exc:
            messagebox.showerror("Cannot update connections", str(exc))
        self._refresh()

    def _disconnect_all(self):
        try:
            managed = [entry["id"] for entry in load()["bridges"] if entry.get("managed")]
            if managed and messagebox.askyesno("Disconnect all", "Disconnect every managed bridge?\n\nPrograms stay open."):
                set_enabled(managed, False)
        except (OSError, ValueError) as exc:
            messagebox.showerror("Cannot update connections", str(exc))
        self._refresh()

    def _manage(self):
        ids = self._selected_ids()
        if len(ids) != 1:
            messagebox.showinfo("Select one", "Tick one bridge to review and check.")
            return
        bridge = next((item for item in available_bridges() if item.id == ids[0]), None)
        BridgeReview(self, bridge, existing_id=ids[0], on_done=self._refresh)

    def _add_bridge(self):
        index = self.new_bridge.current()
        if index >= 0:
            BridgeReview(self, self.catalog[index], on_done=self._refresh)


if __name__ == "__main__":
    from .launch import launch_manager
    raise SystemExit(launch_manager())
