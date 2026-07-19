import pytest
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
