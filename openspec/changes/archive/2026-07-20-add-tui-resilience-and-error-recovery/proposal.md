## Why

During automated testing and manual execution of the OpenWiki TUI, model execution errors (e.g. 502 Bad Gateway) are printed to developer logging panels but leave the main chat history view completely blank, confusing the end-user. Additionally, the setup wizard can exceed the height of standard terminal panels, throwing out-of-bounds layout errors. These fixes will make the TUI resilient and user-friendly.

## What Changes

- Add visual error bubbles to the `ChatHistory` panel when model runs fail.
- Convert the onboarding wizard panel layout to be scrollable when screen space is restricted.

## Capabilities

### New Capabilities
<!-- None -->

### Modified Capabilities
- `tui-scenario-tests`: Adding requirements and scenarios for error display in ChatHistory and scrollable onboarding step flows.

## Impact

- `src/openwiki_py/tui/app.py`: Catches and handles model execution failures inside the run task loop.
- `src/openwiki_py/tui/onboarding/screens.py`: Adapts the wizard panel layout to support scrollbars.
- `tests/tui/test_tui_scenarios.py`: Includes new scenario tests checking for error rendering and small window scroll adjustments.
