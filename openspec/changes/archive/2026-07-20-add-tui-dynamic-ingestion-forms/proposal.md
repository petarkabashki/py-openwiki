## Why

The current `IngestionScreen` handles credential prompts through a single, static input box. This limits configuration to simple single-token setups. Supporting complex data connectors (such as Git credentials requiring username + token, or cloud accounts requiring project + secret key) requires a dynamic form mechanism that presents fields tailored to the selected connector.

## What Changes

- Replace the single credential input field in `IngestionScreen` with a dynamic multi-input form container.
- Auto-generate forms based on selected connector credential schemas.

## Capabilities

### New Capabilities
- `tui-dynamic-ingestion-forms`: Defines requirements for dynamically rendering credentials configuration fields based on connector schemas.

### Modified Capabilities
<!-- None -->

## Impact

- `src/openwiki_py/tui/onboarding/ingestion.py`: Swaps the single Input box for a dynamic form layout mounting key-value fields.
- `tests/tui/test_tui_scenarios.py`: Includes scenario tests asserting dynamic form fields render correctly when selecting multi-parameter connectors.
