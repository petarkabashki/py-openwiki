## Why

Currently, the Python port of OpenWiki (`openwiki-py`) only supports background scheduler installation via Linux `crontab`. This means macOS users cannot natively install background ingestion schedules or system sleep/wake repeat rules (using `launchd` and `pmset`), which are fully supported in the original TypeScript version. Unifying the scheduler across platforms resolves this discrepancy and enables native, automated background execution on both Linux and macOS.

## What Changes

- Implement native macOS `launchd` plist creation, loading, unloading, and deletion within the Python codebase.
- Implement native macOS `pmset` sleep/wake repeat schedules using AppleScript administrator privilege escalation.
- Add dynamic platform detection (`sys.platform`) to automatically route schedule operations to the correct backend (`crontab` on Linux, `launchd` + `pmset` on macOS).
- Update and expand unit tests to cover both OS execution flows using mocking.

## Capabilities

### New Capabilities
- `unified-scheduler`: Dynamically dispatches scheduling operations to macOS launchd/pmset or Linux crontab based on the host operating system.

### Modified Capabilities
<!-- None -->

## Impact

- Modifies `src/openwiki_py/schedules.py` to route logic based on `sys.platform`.
- Modifies `tests/test_schedules.py` to cover both macOS and Linux behavior.
- Requires standard command-line utility tools (`crontab` on Linux, `launchctl` & `pmset` on macOS) to be present on the host OS.
