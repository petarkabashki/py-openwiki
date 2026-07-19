## Why

The current TUI input field suggester only parses the initial command character sequence (e.g. typing `/m` suggests `/model`). It does not provide dynamic, contextual autocompletion for subsequent command parameters, such as listing active provider choices or eligible model ID recommendations. Implementing dynamic suggesters will significantly improve command CLI interactions.

## What Changes

- Implement a context-aware suggester class that parses input parameters in real-time.
- Register autocompletion triggers for `/model` and `/provider` parameters.

## Capabilities

### New Capabilities
- `tui-autocomplete`: Defines requirements for real-time contextual command parameter suggestions.

### Modified Capabilities
<!-- None -->

## Impact

- `src/openwiki_py/tui/widgets.py`: Swaps the static suggester in `ChatInput` with a custom `OpenWikiCommandSuggester`.
- `tests/tui/test_tui_scenarios.py`: Includes automated tests verifying suggestion returns for `/model ` and `/provider ` input fields.
