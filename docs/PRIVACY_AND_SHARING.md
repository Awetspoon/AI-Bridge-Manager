# Privacy and sharing

There are three separate locations:

- The shared repository: manager source, documentation and synthetic tests.
- The installed app: executables and bundled runtime libraries.
- Your private profile: personal bridge scripts, manifests, connection records, paths, icons, workspaces, logs and configuration backups.

Your private profile defaults to %USERPROFILE%/.ai-bridge-manager. Keep it for yourself. A fresh Windows release contains no personal bridge package or connection list. Another user creates their own bridges and settings.

The manager may discover local stdio connections already configured in that user's Codex. Registration requires a connection check and explicit confirmation. Credentials remain private; connection arguments and complete configuration backups can also contain sensitive information.

The source repository and its sharing archive must contain no user's app-specific adapters or bridge list. A Git archive excludes local profiles, ignored runtime output and .git metadata. Never zip a private installed profile and send it as the fresh app.

AI_BRIDGE_DATA_DIR, AI_BRIDGE_SETTINGS and AI_BRIDGE_CODEX_CONFIG can select explicit private locations. CODEX_HOME is respected when no configuration override is supplied. Keep all overrides outside the source repository.

Disconnect only gates requests routed through this manager. It does not change another server's permissions, stop running work, or revoke separate client connections.

Keep original configurations and adapter code privately when moving to a new manager version. Do not put migration backups in the sharing repo.
