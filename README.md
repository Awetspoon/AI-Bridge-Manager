# AI Bridge Manager

A Windows control panel for keeping track of your own local app bridges and blocking new requests when you disconnect them.

This is the shareable manager framework. It contains no app-specific adapters, personal connection list, credentials or user settings. The installed program and each user's private bridges are separate from this repository.

## Use the desktop app

Extract the Windows release ZIP and run AI Bridge Manager.exe. Install.ps1 can copy the program to your user Apps folder and create a Desktop shortcut. Keep its background worker and _internal folder beside it.

A new user starts with no saved connections or bridge packages. Existing local connections already configured in that user's Codex may be discovered. The manager does not call a model API or require an API key.

Use **How to** for a short guide and a copy-and-paste request for Codex or ChatGPT. Ask the assistant to create a bridge for the app you choose, in your private bridge folder. Refresh the manager, select the bridge, use Review / Add to check the connection, review the tools and confirm registration.

[Quick how-to](docs/HOW_TO.md) | [Desktop app](docs/DESKTOP_APP.md) | [Private bridge development](docs/ADDING_A_BRIDGE.md)

## Keep personal bridges private

Each person's profile defaults to %USERPROFILE%/.ai-bridge-manager. App-specific scripts, manifests, paths, connection records, workspaces and logs belong there. None are included in this repository or a fresh release.

Every new bridge gets a separate folder and script. The manager discovers those private packages automatically; no central app list needs editing.

Disconnect blocks new action requests through a managed bridge. It leaves apps open and does not cancel work already running. Separate connections to the same app keep their own access.

## Source setup and checks

Install Python 3.12 or newer with Tcl/Tk support, then run Setup.ps1 -Adapters and open Start.cmd. All runtime settings remain outside the checkout.

Run the synthetic checks with:

    python -m unittest discover -s tests -v
    python tools/check_share.py

The test suite creates isolated temporary profiles automatically.

## Build and share

Install requirements-build.txt into a separate build environment. Run tools/Build-Windows.ps1 with its Python path and an output directory outside this repository.

Share the fresh Windows ZIP or a Git source archive. Do not share your installed private profile or zip the entire used working folder. See [privacy and sharing](docs/PRIVACY_AND_SHARING.md).

Local MCP registration uses the AI client's own configuration. ChatGPT on the web uses a separate plugin connection. See the [official OpenAI guide](https://learn.chatgpt.com/docs/extend/mcp).
