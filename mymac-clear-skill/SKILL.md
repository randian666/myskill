---
name: mymac-clear-skill
description: Safely analyze macOS disk usage and create a self-contained HTML cleanup report. Use when a user needs to recover Mac disk space, identify large or old files, find apps unused for over a month, review caches, logs, temporary files, broken links or preference files, or receive cleanup suggestions. Never delete anything automatically; protect active Codex sessions and workspaces.
---

# Mac Disk Cleanup Report

Generate evidence first. This skill only scans and reports; never run deletion commands, empty Trash, invoke `sudo`, or use cleanup/prune commands. Ask before any future removal and give a preview, expected recovery, effect, and rollback option.

## Run the report

1. Confirm the target home directory and output path when they differ from the current user. Use the current user by default.
2. Run the bundled scanner. It reads only user-accessible paths and produces a standalone HTML file.

```bash
python3 scripts/macos_cleanup_report.py --output ~/Desktop/mac-cleanup-report.html
```

Useful options:

```bash
# Include files at least 500 MB and mark candidates old after 90 days
python3 scripts/macos_cleanup_report.py --large-mb 500 --old-days 90 --output ~/Desktop/mac-cleanup-report.html

# Narrow a potentially slow scan to known folders
python3 scripts/macos_cleanup_report.py --roots ~/Downloads ~/Documents --output ~/Desktop/mac-cleanup-report.html
```

3. Open or share the generated HTML report. Explain that “last used” is Spotlight metadata when available; otherwise it is an explicitly labelled modification-time fallback, never proof that an app can be removed.
4. Discuss candidates by risk. Do not suggest removing an application merely because it is old. Preserve app data, licenses, media libraries, and anything marked protected.

## Required safeguards

Read [references/safety-and-categories.md](references/safety-and-categories.md) before recommending a cleanup action. In particular, preserve the dynamically detected current workspace/output directory and these active Codex locations:

- `~/.codex/sessions`, `archived_sessions`, `skills`, `plugins`, `visualizations`, `generated_images`, `sqlite`, `shell_snapshots`, `process_manager`, `node_repl`, and `.tmp`
- the Codex workspace under `~/Documents/Codex` (including the current task), unless the user explicitly selects a completed, backed-up project

The script displays protected paths only as exclusions. Never reclassify them as deletable based on age or size.

## Interpret report sections

- **Large and old files:** review individually; source data, installers, archives, and recordings may be valuable.
- **Apps unused for 30+ days:** usage is a review signal only. Offer uninstall through Finder or the app vendor’s uninstaller after confirmation.
- **System junk candidates:** caches, logs, temporary files, and Trash are reported with category-specific impact. Quit relevant apps before clearing their cache.
- **Potentially broken items:** broken symbolic links and invalid preference plist files are diagnostic leads, not automatic deletion targets. Back up and identify the owning app first.

## Follow-up cleanup

For every user-approved item, state the exact path, size, why it is a candidate, what may change after removal, and a safer recovery route (move to a dated review folder or use the app's built-in cleanup). Do not give bulk recursive deletion commands. Re-run the report after user-performed cleanup to verify reclaimed capacity.
