## 1. UI Refactoring

- [x] 1.1 Replace `#credential-input` with a `#credentials-form` container in `src/openwiki_py/tui/onboarding/ingestion.py`.
- [x] 1.2 Add `#credentials-form` styling rule to `IngestionScreen.CSS`.

## 2. Dynamic Input Fields Population

- [x] 2.1 Dynamic form rendering in `IngestionScreen.render_view()` based on connector schema fields.
- [x] 2.2 Retrieve and save credential form inputs dynamically in ingestion save handler.

## 3. Verification & Testing

- [x] 3.1 Implement automated scenario tests verifying form rendering inside `tests/tui/test_tui_scenarios.py`.
- [x] 3.2 Run the full test suite (`PYTHONPATH=src uv run pytest`) to ensure all 245+ tests are green.
