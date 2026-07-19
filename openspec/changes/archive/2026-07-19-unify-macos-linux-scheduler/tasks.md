## 1. macOS Launchd Support

- [x] 1.1 Implement simple cron-to-launchd parser helper `parse_launchd_calendar_interval` in `src/openwiki_py/schedules.py`
- [x] 1.2 Implement plist XML generator `create_launch_agent_plist` in `src/openwiki_py/schedules.py`
- [x] 1.3 Implement launchd lifecycle controllers `unload_launch_agent`, `remove_launch_agent_plist`, and `is_launch_agent_loaded` in `src/openwiki_py/schedules.py`

## 2. macOS Power wake repeating schedule (pmset)

- [x] 2.1 Implement `install_openwiki_power_schedule` and `cancel_openwiki_power_schedule` using `osascript` in `src/openwiki_py/schedules.py`
- [x] 2.2 Implement schedule repeat parsing helpers `parse_repeat_schedule_time` and `parse_pmset_days` in `src/openwiki_py/schedules.py`

## 3. Dynamic Dispatcher and Interface Refactoring

- [x] 3.1 Refactor `install_connector_schedule` to install launchd agents on macOS and crontab lines on Linux/Unix
- [x] 3.2 Refactor `pause_connector_schedules`, `resume_connector_schedules`, and `delete_connector_schedules` to clean up launchd plist / crontab and call power schedule reconciliation

## 4. Unit Testing

- [x] 4.1 Update `tests/test_schedules.py` to assert correct mock behaviors for macOS launchd/pmset and Linux crontab execution
- [x] 4.2 Run the test suite and verify 100% of unit tests pass under `PYTHONPATH=src uv run --offline pytest`
