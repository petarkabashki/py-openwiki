## 1. Suggester Implementation

- [x] 1.1 Implement `OpenWikiCommandSuggester(Suggester)` inside `src/openwiki_py/tui/widgets.py`.
- [x] 1.2 Update the `ChatInput` widget to mount `OpenWikiCommandSuggester` instead of static `SuggestFromList`.

## 2. Parameter Extraction & Matching

- [x] 2.1 Add prefix matching logic for `/provider ` options in `OpenWikiCommandSuggester.get_suggestion`.
- [x] 2.2 Add dynamic model ID suggestion lookup matching the active provider in `OpenWikiCommandSuggester.get_suggestion`.

## 3. Verification & Testing

- [x] 3.1 Add automated test scenarios verifying autocomplete values inside `tests/tui/test_tui_scenarios.py`.
- [x] 3.2 Run the full test suite (`PYTHONPATH=src uv run pytest`) to verify that all 244+ tests are green.
