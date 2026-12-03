# Repository rules

- This repository contains only the shareable manager framework, UI, build scripts, documentation and synthetic tests.
- Never add anyone's app-specific bridges, bridge manifests, connection list, personal settings, credentials, icons, work history, snapshots or installed application files to this repository or its Git history.
- Every personal bridge belongs in that user's private profile under bridges/<id>/, with its own bridge.py, bridge.json and helpers. The new-bridge command always creates it there, outside this repository.
- Keep the installed app, private profiles and source repository separate. Fresh distribution packages contain no app-specific bridge packages or preconfigured connections.
- The catalog discovers private bridge packages. Do not append application branches to a central dispatcher.
- Default settings must be empty. Runtime output, logs, builds, dependencies and profiles stay outside the checkout.
- Tests must isolate temporary synthetic profiles before importing app modules. Never test against real user configuration or installed projects.
- Run python -m unittest discover -s tests -v after changes. Run tools/check_share.py before delivery.
- Verify the sharing archive and Git history contain no personal bridge list. Preserve the user's private adapters and existing state before cleaning shared source.
- State native/runtime testing boundaries honestly; metadata handshakes do not prove every app operation.
