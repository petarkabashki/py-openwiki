## Why

Currently, the OpenWiki TUI app lacks automated scenario tests for verifying interactive slash commands, credential inputs (API keys), and onboarding workflow transitions. Adding these tests guarantees the reliability of the interactive interface, resolves the streaming response blank screen bug, and ensures that user preferences are persisted to `~/.openwiki/.env` across sessions.

## What Changes

- Add a robust testing fixture `isolated_tui_env` to redirect all home directory reads and writes (e.g., `.env`, `onboarding.json`) to a isolated temporary path during test runs.
- Implement automated scenario tests verifying model selection updates via `/model <id>` slash command.
- Implement scenario tests verifying password-masking and environment persistence for `/api-key` and `/langsmith-key` slash commands.
- Implement multi-step onboarding wizard scenario tests programmatically simulating inputs from step 1 through step 5, ensuring correct transition to the ingestion screen.
- Fix a rendering bug in the TUI stream event handler (`app.py`) that filters out model stream text from subgraph run events.

## Capabilities

### New Capabilities
- `tui-scenario-tests`: Automated scenario testing for interactive TUI commands, input masking, onboarding wizard flows, and environment config persistence.

### Modified Capabilities
<!-- None -->

## Impact

- **Affected Area**: `src/openwiki_py/tui/app.py` (fixed stream filtering bug).
- **Tests Added**: `tests/tui/test_tui_scenarios.py` (expanded with new tests).
- **Dependencies**: No new external dependencies.
