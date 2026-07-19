## 1. Bug Fixes

- [x] 1.1 Update `handle_stream_event` in `src/openwiki_py/tui/app.py` to allow text events from both "main" and "subgraph" sources.

## 2. Test Fixture Setup

- [x] 2.1 Add the `isolated_tui_env` fixture to `tests/tui/test_tui_scenarios.py` utilizing target path overrides for openwiki config files.

## 3. TUI Test Scenarios

- [x] 3.1 Implement scenario tests for the `/model <model-id>` slash command verifying header updates and `.env` persistence.
- [x] 3.2 Implement scenario tests for the `/api-key` and `/langsmith-key` slash commands, asserting password masking toggles and environment persistence.
- [x] 3.3 Implement scenario tests for the multi-step `OnboardingScreen` and `IngestionScreen` flow, verifying step navigations, validations, and connector setup completions.

## 4. Verification

- [x] 4.1 Run the full test suite (`PYTHONPATH=src uv run pytest`) to verify that all 239+ tests are green.
