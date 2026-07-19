import pytest
from unittest import mock
from openwiki_py.ingestion import (
    parse_ingestion_target,
    SourceInstanceTarget,
    is_deterministic_connector,
    resolve_ingestion_source_instances,
    run_openwiki_ingestion,
)

def test_parse_ingestion_target():
    assert parse_ingestion_target("all") == "all"
    assert parse_ingestion_target("google") == "google"
    
    target = parse_ingestion_target("custom-instance-1")
    assert isinstance(target, SourceInstanceTarget)
    assert target.id == "custom-instance-1"
    
    assert parse_ingestion_target("invalid!target") is None

def test_is_deterministic_connector():
    assert is_deterministic_connector({"supportsAgenticDiscovery": False}) is True
    assert is_deterministic_connector({"supportsAgenticDiscovery": True}) is False

def test_resolve_ingestion_source_instances():
    config = {
        "sourceInstances": [
            {
                "id": "slack-1",
                "connectorId": "slack",
                "connectedAt": "2026-07-19T00:00:00Z"
            },
            {
                "id": "gmail-1",
                "connectorId": "google",
                "connectedAt": "2026-07-19T00:00:00Z"
            }
        ]
    }
    
    # Target: "all"
    res_all = resolve_ingestion_source_instances("all", config, {})
    assert len(res_all) == 2
    
    # Target: "google"
    res_google = resolve_ingestion_source_instances("google", config, {})
    assert len(res_google) == 1
    assert res_google[0]["id"] == "gmail-1"
    
    # Target: SourceInstanceTarget("slack-1")
    res_slack_inst = resolve_ingestion_source_instances(SourceInstanceTarget("slack-1"), config, {})
    assert len(res_slack_inst) == 1
    assert res_slack_inst[0]["connectorId"] == "slack"

@pytest.mark.asyncio
@mock.patch("openwiki_py.ingestion.run_openwiki_agent")
@mock.patch("openwiki_py.ingestion.read_openwiki_onboarding_config")
@mock.patch("openwiki_py.ingestion.load_openwiki_env")
async def test_run_openwiki_ingestion_success(mock_load_env, mock_read_config, mock_run_agent):
    mock_read_config.return_value = {
        "wikiGoal": "Keep docs fresh",
        "sourceInstances": [
            {
                "id": "gmail-1",
                "connectorId": "google",
                "connectedAt": "2026-07-19T00:00:00Z",
                "ingestionGoal": "Read newsletters"
            }
        ]
    }
    mock_run_agent.return_value = {"success": True}
    
    # Mock connector ingest function
    mock_ingest = mock.MagicMock()
    mock_ingest.return_value = {
        "status": "success",
        "message": "Pulled 2 messages",
        "rawFiles": ["gmail/file1.json"]
    }
    
    mock_connector = {
        "id": "google",
        "displayName": "Gmail",
        "supportsAgenticDiscovery": False,
        "ingest": mock_ingest
    }
    
    with mock.patch("openwiki_py.ingestion.create_connector_registry") as mock_registry:
        mock_registry.return_value = {"google": mock_connector}
        
        res = await run_openwiki_ingestion(
            cwd="/cwd",
            options={
                "target": "google",
                "modelId": "gpt-4o"
            }
        )
        
        assert len(res["results"]) == 1
        assert res["results"][0]["status"] == "agent-updated"
        assert res["results"][0]["connectorId"] == "google"
        
        assert mock_ingest.called
        assert mock_run_agent.called
        agent_args, agent_kwargs = mock_run_agent.call_args
        assert agent_args[0] == "update"
        options = agent_args[2]
        assert options.modelId == "gpt-4o"
        assert "Run an OpenWiki source update for Gmail (google)" in options.userMessage
