import pytest
import os
from unittest import mock
from openwiki_py.schedules import (
    validate_cron_expression,
    describe_cron_expression,
    get_suggested_cron_expression,
    install_connector_schedule,
    pause_connector_schedules,
    resume_connector_schedules,
    delete_connector_schedules,
    format_schedule_mutation_result,
)

def test_validate_cron_expression():
    res = validate_cron_expression("0 2 * * *")
    assert res["valid"] is True
    assert "description" in res
    assert "2:00 AM" in res["description"] or "2" in res["description"]
    
    res_err = validate_cron_expression("invalid cron")
    assert res_err["valid"] is False
    assert "error" in res_err

def test_describe_cron_expression():
    desc = describe_cron_expression("30 14 * * 1-5")
    assert "2:30 PM" in desc or "14" in desc

def test_get_suggested_cron_expression():
    config = {
        "ingestionSchedule": {
            "expression": "0 4 * * *"
        }
    }
    assert get_suggested_cron_expression(config) == "0 4 * * *"
    assert get_suggested_cron_expression({}) == "0 2 * * *"

@pytest.mark.asyncio
async def test_schedule_install_darwin_warning():
    with mock.patch("subprocess.run") as mock_run:
        mock_run.return_value = mock.Mock(returncode=1, stderr="no crontab for grenada")
        res = await install_connector_schedule("git-repo", "0 2 * * *", "/cwd")
        assert res["expression"] == "0 2 * * *"
        assert "warning" not in res
        mock_run.assert_has_calls([
            mock.call(["crontab", "-l"], capture_output=True, text=True),
            mock.call(["crontab", "-"], input=mock.ANY, text=True, check=True, capture_output=True)
        ])

@pytest.mark.asyncio
async def test_pause_resume_delete_schedules():
    config = {
        "sourceInstances": [],
        "sources": {},
        "ingestionSchedule": {
            "expression": "0 2 * * *",
            "description": "Every day at 2:00 AM",
            "updatedAt": "2026-07-19T00:00:00Z"
        }
    }
    
    with mock.patch("subprocess.run") as mock_run:
        mock_run.return_value = mock.Mock(returncode=0, stdout="")
        
        # Test Pause
        pause_res = await pause_connector_schedules(config, "all")
        assert pause_res["connectorIds"] == ["all"]
        new_config = pause_res["config"]
        assert "pausedAt" in new_config["ingestionSchedule"]
        
        # Test Resume
        resume_res = await resume_connector_schedules(new_config, "/cwd", "all")
        assert resume_res["connectorIds"] == ["all"]
        new_config2 = resume_res["config"]
        assert "pausedAt" not in new_config2["ingestionSchedule"] or new_config2["ingestionSchedule"].get("pausedAt") is None
        
        # Test Delete
        delete_res = await delete_connector_schedules(new_config2, "all")
        assert delete_res["connectorIds"] == ["all"]
        assert "ingestionSchedule" not in delete_res["config"]

def test_format_schedule_mutation_result():
    res = {
        "connectorIds": ["all"],
        "skippedConnectorIds": [],
        "warnings": ["Some warning"]
    }
    out = format_schedule_mutation_result("pause", res)
    assert "Successfully paused schedule for: all" in out
    assert "Warning: Some warning" in out

@pytest.mark.asyncio
async def test_schedule_install_macos_launchd():
    with mock.patch("sys.platform", "darwin"):
        with mock.patch("subprocess.run") as mock_run:
            with mock.patch("builtins.open", mock.mock_open()) as mock_file:
                with mock.patch("os.makedirs") as mock_makedirs:
                    with mock.patch("os.chmod") as mock_chmod:
                        with mock.patch("openwiki_py.schedules.get_launch_agent_path", return_value="/path/to/plist"):
                            res = await install_connector_schedule("git-repo", "0 2 * * *", "/cwd")
                            assert res["expression"] == "0 2 * * *"
                            assert "warning" not in res
                            assert res["launchAgentPath"] == "/path/to/plist"
                            
                            mock_makedirs.assert_any_call(os.path.expanduser("~/Library/LaunchAgents"), exist_ok=True)
                            mock_file.assert_called_once()
                            mock_run.assert_any_call(["launchctl", "bootstrap", mock.ANY, "/path/to/plist"], check=True, capture_output=True, text=True)

@pytest.mark.asyncio
async def test_pause_resume_delete_macos_schedules():
    config = {
        "sourceInstances": [],
        "sources": {},
        "ingestionSchedule": {
            "expression": "0 2 * * *",
            "description": "Every day at 2:00 AM",
            "updatedAt": "2026-07-19T00:00:00Z",
            "launchAgentPath": "/path/to/plist"
        },
        "powerManagement": {
            "pmset": {
                "enabled": True,
                "days": "MTWRFSU",
                "wakeTime": "01:58:00",
                "sleepTime": "02:30:00"
            }
        }
    }
    with mock.patch("sys.platform", "darwin"):
        with mock.patch("subprocess.run") as mock_run:
            with mock.patch("os.path.exists", return_value=True):
                with mock.patch("openwiki_py.schedules.get_launch_agent_path", return_value="/path/to/plist"):
                    # Test Pause on macOS
                    pause_res = await pause_connector_schedules(config, "all")
                    assert pause_res["connectorIds"] == ["all"]
                    mock_run.assert_any_call(["launchctl", "bootout", mock.ANY], capture_output=True, text=True)
                    mock_run.assert_any_call(["osascript", "-e", "do shell script 'pmset repeat cancel' with administrator privileges"], check=True, capture_output=True, text=True)

                    # Test Delete on macOS
                    with mock.patch("os.remove") as mock_remove:
                        delete_res = await delete_connector_schedules(config, "all")
                        assert delete_res["connectorIds"] == ["all"]
                        mock_remove.assert_called_once_with("/path/to/plist")

