# Safety and Category Reference

## Always protect

Never recommend automatic cleanup of macOS system directories, `/System`, `/private`, `/usr`, `/bin`, `/sbin`, `/var/db`, app bundles in use, Time Machine backups, Photos libraries, Mail, Messages, Keychain, iCloud Drive, MobileSync backups, Application Support, Containers, Group Containers, or user documents. Treat cloud placeholders and external volumes as out of scope.

Preserve Codex state and active projects: `~/.codex/sessions`, `archived_sessions`, `skills`, `plugins`, `visualizations`, `generated_images`, `sqlite`, `shell_snapshots`, `process_manager`, `node_repl`, `.tmp`, and `~/Documents/Codex`. Also preserve the scanner output and current working directory.

## Report categories

| Category | Meaning | Recommendation |
| --- | --- | --- |
| Large / old files | Files that exceed the selected size or age threshold | Review one by one; never infer disposal from age. |
| Inactive apps | `.app` bundles with Spotlight last-use metadata older than the threshold | Consider vendor uninstall only after checking app data and licenses. |
| Cache / logs / temp | Re-creatable application data, diagnostics, or temporary content | Usually reviewable; quit owning apps and explain possible slower next launch. |
| Trash | User-deleted files still occupying space | Safe only after user review; report, do not empty automatically. |
| Broken items | Broken symlinks or preference files rejected by `plutil` | Investigate ownership; do not delete as a bulk repair. |

## Severity labels

- **Review first:** default label for personal files, app remnants, and old apps.
- **Usually safe after review:** cache, old logs, temporary files, and Trash.
- **Diagnostic only:** invalid plist or broken link; resolve through the owning app or restore from backup.
- **Protected:** never include in cleanup estimates or commands.
