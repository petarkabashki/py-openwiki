## Context

The Python version of OpenWiki (`openwiki-py`) recently implemented a native Linux `crontab` scheduler. However, macOS users expect native integration with `launchd` and system repeating wake rules (`pmset`), as provided by the TypeScript version of OpenWiki. Currently, macOS scheduling is fallback-only (unimplemented). This design covers the implementation of a dynamic platform-aware scheduler in `schedules.py`.

## Goals / Non-Goals

**Goals:**
- Detect the host OS platform dynamically.
- Implement macOS `launchd` support (using plist installation under `~/Library/LaunchAgents/` and `launchctl` commands).
- Implement macOS `pmset` power schedule wake rules (with AppleScript administrator privilege escalation).
- Unify interface signatures so consumers (TUI/CLI) call standard functions regardless of the host OS.

**Non-Goals:**
- Windows task scheduler support.
- Scheduling connector-specific ingest runs (only unified schedule operations are supported).

## Decisions

### Decision 1: Use `launchd` over `crontab` on macOS
- **Choice**: Write to `~/Library/LaunchAgents/com.openwiki.ingestion.plist` and call `launchctl bootstrap gui/UID`.
- **Alternatives Considered**: Using standard crontab on macOS.
- **Rationale**: Apple has deprecated crontab and sometimes blocks cron runs in modern macOS versions via Sandbox/TCC permissions. `launchd` is the modern, supported standard for macOS and matches the behavior of the upstream TypeScript codebase.

### Decision 2: Use AppleScript for `pmset` Privilege Escalation
- **Choice**: Call `osascript -e "do shell script 'pmset repeat ...' with administrator privileges"`.
- **Alternatives Considered**: Asking users to run the CLI as `sudo` or root.
- **Rationale**: `pmset repeat` requires root permissions. Forcing the entire OpenWiki CLI to run as root is a security risk. Using `osascript` specifically triggers a GUI authentication prompt for the root command, keeping permissions narrow and native.

## Risks / Trade-offs

- **[Risk] User cancels the macOS prompt** → **[Mitigation]** The Python code SHALL catch `subprocess` errors during `osascript` runs, log a warning inside the onboarding configuration block, but otherwise complete the run gracefully (allowing the schedule to function while awake).
- **[Risk] Path changes across runs** → **[Mitigation]** Dynamically compute `sys.executable` (current Python interpreter) and `sys.argv[0]` (cli script entrypoint) to construct program arguments inside the launchd plist.
