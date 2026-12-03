"""App discovery, a real connection check, and explicit registration review."""
from __future__ import annotations
import asyncio
import json
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext, ttk
from pathlib import Path
from ..core import checks, store
from ..core.catalog import Bridge, register_bridge
from ..core.detection import detect_bridge
from ..core.paths import REPO_ROOT, SETTINGS_FILE, settings
from .tasks import background
from .branding import window_icon


class BridgeReview(tk.Toplevel):
    def __init__(self, parent, bridge: Bridge | None, *, existing_id: str = "", on_done=None):
        super().__init__(parent)
        self.bridge, self.existing_id, self.on_done = bridge, existing_id, on_done
        self.result = None
        self.roots_setting = bridge.roots_setting if bridge else "source_roots"
        self.path_vars = {}
        self.title("AI Bridge Manager - Review bridge access")
        window_icon(self)
        self.geometry("820x740")
        self.minsize(720, 640)
        self.transient(parent)
        main = ttk.Frame(self, padding=18)
        main.pack(fill="both", expand=True)
        main.columnconfigure(1, weight=1)
        name = bridge.name if bridge else (store.get_bridge(existing_id) or {}).get("name", existing_id)
        ttk.Label(main, text=name, font=("Segoe UI", 16, "bold")).grid(row=0, column=0, columnspan=3, sticky="w")
        permissions = bridge.access if bridge else ("Uses the tools exposed by your existing local MCP server.",)
        ttk.Label(main, text="\n".join(permissions) or "Review the tools returned by the connection check.",
                  wraplength=760).grid(row=1, column=0, columnspan=3, sticky="ew", pady=(6, 10))
        row = 2
        if bridge and not existing_id:
            discovered = detect_bridge(bridge)
            configured = settings().get("paths", {})
            fields = list(dict.fromkeys([*bridge.required_paths, *(rule["setting"] for rule in bridge.detection if "setting" in rule)]))
            for key in fields:
                variable = tk.StringVar(value=configured.get(key) or discovered["found"].get(key, ""))
                self.path_vars[key] = variable
                ttk.Label(main, text=key.replace("_", " ").title()).grid(row=row, column=0, sticky="w", padx=(0, 8))
                ttk.Entry(main, textvariable=variable).grid(row=row, column=1, sticky="ew", pady=3)
                kind = next((rule.get("kind") for rule in bridge.detection if rule.get("setting") == key), "file")
                ttk.Button(main, text="Browse", command=lambda v=variable, k=kind: self.browse(v, k)).grid(row=row, column=2, padx=(8, 0))
                row += 1
        ttk.Label(main, text="Input folders for adapters that use this setting (one per line)").grid(
            row=row, column=0, columnspan=3, sticky="w", pady=(8, 2))
        row += 1
        self.roots = scrolledtext.ScrolledText(main, height=3, wrap="none")
        self.roots.grid(row=row, column=0, columnspan=3, sticky="ew")
        self.roots.insert("1.0", "\n".join(settings().get(self.roots_setting, settings().get("source_roots", []))))
        row += 1
        ttk.Label(main, text="Check starts the bridge and reads its tool list and declared connection status. It does not run editing tools.",
                  wraplength=760).grid(row=row, column=0, columnspan=3, sticky="ew", pady=(8, 4))
        row += 1
        self.output = scrolledtext.ScrolledText(main, height=11, wrap="word", state="disabled")
        self.output.grid(row=row, column=0, columnspan=3, sticky="nsew")
        main.rowconfigure(row, weight=1)
        row += 1
        self.reviewed = tk.BooleanVar(value=False)
        ttk.Checkbutton(main, text="I reviewed these tools and want this connection registered with my AI client.",
                        variable=self.reviewed, command=self.update_register).grid(row=row, column=0, columnspan=3, sticky="w", pady=8)
        row += 1
        buttons = ttk.Frame(main)
        buttons.grid(row=row, column=0, columnspan=3, sticky="ew")
        self.check_button = ttk.Button(buttons, text="Check connection", command=self.check)
        self.check_button.pack(side="left")
        self.register_button = ttk.Button(buttons, text="Register bridge", command=self.register, state="disabled")
        self.register_button.pack(side="left", padx=8)
        ttk.Button(buttons, text="Close", command=self.destroy).pack(side="right")
        self.show("Run Check connection, review the returned tools, then confirm registration.")

    def browse(self, variable, kind):
        selected = filedialog.askdirectory(parent=self) if kind == "directory" else filedialog.askopenfilename(parent=self)
        if selected:
            variable.set(selected)
            self.result = None
            self.update_register()

    def show(self, text):
        self.output.configure(state="normal")
        self.output.delete("1.0", "end")
        self.output.insert("1.0", text)
        self.output.configure(state="disabled")

    def save_form(self):
        value = settings()
        configured = dict(value.get("paths", {}))
        for key, variable in self.path_vars.items():
            text = variable.get().strip()
            if text and not Path(text).expanduser().is_absolute():
                raise ValueError("Use an absolute path for " + key)
            configured[key] = text
        roots = [line.strip() for line in self.roots.get("1.0", "end").splitlines() if line.strip()]
        if any(not Path(value).expanduser().is_absolute() for value in roots):
            raise ValueError("Allowed input folders must be absolute paths")
        value["paths"] = configured
        value[self.roots_setting] = roots
        store._atomic_text(SETTINGS_FILE, json.dumps(value, indent=2) + "\n")

    def check(self):
        try:
            self.save_form()
        except (OSError, ValueError) as exc:
            messagebox.showerror("Settings", str(exc), parent=self)
            return
        self.result = None
        self.reviewed.set(False)
        self.update_register()
        self.check_button.configure(state="disabled")
        self.show("Checking connection...")
        if self.existing_id:
            server = store._codex_servers().get(self.existing_id, {})
            command = [server.get("command", ""), *server.get("args", [])]
            entry = store.get_bridge(self.existing_id) or {}
            status_tool = self.bridge.status_tool if self.bridge and entry.get("enabled") else ""
            operation = lambda: asyncio.run(checks.probe(command, cwd=server.get("cwd"), env=server.get("env"), status_tool=status_tool))
        else:
            operation = lambda: checks.check_bridge(self.bridge)
        background(self, operation, self.checked)

    def checked(self, result, error):
        self.check_button.configure(state="normal")
        self.result = result if not error else None
        if error or not result.get("mcp_ready"):
            self.show(error or result.get("error", "The bridge did not respond."))
        else:
            tools = "\n".join("- " + item["name"] + ": " + item["description"] for item in result["tools"])
            text = "Bridge handshake passed. " + str(len(result["tools"])) + " tools returned.\n\n" + tools
            if result.get("status_checked"):
                text += "\n\nApp connection status:\n" + json.dumps(result.get("app_status"), indent=2)
            else:
                text += "\n\nOnly the bridge handshake was checked; app actions are not proven."
            if result.get("error"):
                text += "\n\n" + result["error"]
            self.show(text)
        self.update_register()

    def update_register(self):
        ready = bool(self.result and self.result.get("mcp_ready") and self.reviewed.get())
        self.register_button.configure(state="normal" if ready else "disabled")

    def register(self):
        if not self.result or not self.result.get("mcp_ready") or not self.reviewed.get():
            return
        try:
            if self.existing_id:
                result = store.install_proxy(self.existing_id)
            else:
                # Re-save and validate the check fingerprint so edits after checking cannot silently register.
                self.save_form()
                result = register_bridge(self.bridge.id)
        except (OSError, ValueError) as exc:
            messagebox.showerror("Registration", str(exc), parent=self)
            return
        messagebox.showinfo("Registration", result, parent=self)
        if self.on_done:
            self.on_done()
        self.destroy()
