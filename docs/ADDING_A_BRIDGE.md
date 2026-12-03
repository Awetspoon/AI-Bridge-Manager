# Create a private bridge

Use the example request in the [quick how-to](HOW_TO.md), or run the installed background worker with:

    "AI Bridge Worker.exe" new-bridge my_app "My App"

From a source checkout, use:

    python -m ai_bridge_manager new-bridge my_app "My App"

Both commands create a separate package in your private profile, outside the source repository:

    bridges/my_app/bridge.py
    bridges/my_app/bridge.json
    bridges/my_app/__init__.py

Keep app-specific helpers beside that script. Never add personal adapters, manifests, paths or connection records to this manager repo.

The manifest declares a display name, required path-setting names, readable access descriptions, optional passive detection rules and a read-only status tool. Detection rules use executable names and bounded known-location patterns. Actual paths belong in the private settings file.

The bridge runs through the MCP SDK included with the installed worker. The template only exposes a synthetic connection check until an assistant implements the app interface. If an adapter needs dependencies outside the worker's bundled libraries, run a separately installed MCP server through a private external-server wrapper.

Refresh the manager to discover your package. Review access, run Check connection and explicitly register it. Each app stays separate; the core and UI need no app-specific branches.
