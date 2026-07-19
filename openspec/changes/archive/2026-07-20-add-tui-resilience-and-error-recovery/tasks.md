## 1. Chat UI Error Visibility

- [x] 1.1 Catch runtime exceptions inside `run_agent_task` in `src/openwiki_py/tui/app.py`.
- [x] 1.2 Format and append styled error card messages to `ChatHistory` when LLM agent runs fail.

## 2. Scrollable Onboarding Panel

- [x] 2.1 Refactor onboarding panel container from `Vertical` to `VerticalScroll` in `src/openwiki_py/tui/onboarding/screens.py`.
- [x] 2.2 Apply `max-height` and overflow CSS styling to the onboarding panel to ensure it yields scrollbars in small dimensions.

## 3. Verification & Testing

- [x] 3.1 Add automated test `test_tui_run_failure_renders_error_message` inside `tests/tui/test_tui_scenarios.py`.
- [x] 3.2 Add automated test `test_tui_onboarding_scroll_behavior` running with a constrained layout size.
- [x] 3.3 Run `PYTHONPATH=src uv run pytest` to ensure all 242+ tests are passing.
