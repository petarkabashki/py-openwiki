import json
import os
from pathlib import Path
from unittest import mock
import tempfile
from openwiki_py.connectors.sources.slack import (
    clamp,
    ingest,
)
from openwiki_py.openwiki_home import (
    get_connector_config_path,
    get_connector_raw_dir,
)

def test_clamp():
    assert clamp(5, 1, 10) == 5
    assert clamp(0, 1, 10) == 1
    assert clamp(15, 1, 10) == 10
    assert clamp(None, 1, 10) == 1

def test_slack_connector_skipped_when_disabled():
    with tempfile.TemporaryDirectory() as tmpdir:
        with mock.patch("openwiki_py.openwiki_home.openwiki_home_dir", Path(tmpdir)):
            res = ingest()
            assert res["status"] == "skipped"
            assert "Slack connector is not enabled" in res["message"]

def test_slack_connector_error_when_token_missing():
    with tempfile.TemporaryDirectory() as tmpdir:
        with mock.patch("openwiki_py.openwiki_home.openwiki_home_dir", Path(tmpdir)):
            # Enable connector in config
            config_path = get_connector_config_path("slack")
            config_path.parent.mkdir(parents=True, exist_ok=True)
            with open(config_path, "w") as f:
                json.dump({"enabled": True}, f)
                
            with mock.patch.dict(os.environ, {}):
                if "OPENWIKI_SLACK_USER_TOKEN" in os.environ:
                    del os.environ["OPENWIKI_SLACK_USER_TOKEN"]
                res = ingest()
                assert res["status"] == "error"
                assert "OPENWIKI_SLACK_USER_TOKEN is required" in res["message"]

@mock.patch("openwiki_py.connectors.sources.slack.slack_api")
@mock.patch("openwiki_py.connectors.sources.slack.get_oauth_access_token")
def test_slack_connector_ingestion_success(mock_get_token, mock_api):
    mock_get_token.return_value = "xoxp-mock-token"
    
    # Setup API returns
    def side_effect(token, method, params):
        if method == "auth.test":
            return {"ok": True, "user_id": "U12345", "team": "Mock Team", "team_id": "T123", "url": "https://mock.slack.com"}
        elif method == "users.info":
            return {"ok": True, "user": {"id": "U12345", "name": "mock-user"}}
        elif method == "conversations.list":
            return {"ok": True, "channels": [
                {"id": "C1", "name": "general", "is_archived": False, "updated": 1000}
            ]}
        elif method == "conversations.history":
            return {"ok": True, "messages": [
                {"user": "U12345", "text": "Hello world", "ts": "1600000000.000000"}
            ]}
        elif method == "search.messages":
            return {"ok": True, "messages": {
                "matches": [
                    {"channel": {"id": "C1", "name": "general"}, "user": "U12345", "text": "Search hit", "ts": "1600000005.000000"}
                ],
                "total": 1
            }}
        return {"ok": True}
        
    mock_api.side_effect = side_effect
    
    with tempfile.TemporaryDirectory() as tmpdir:
        home_path = Path(tmpdir)
        with mock.patch("openwiki_py.openwiki_home.openwiki_home_dir", home_path):
            config_path = get_connector_config_path("slack")
            config_path.parent.mkdir(parents=True, exist_ok=True)
            with open(config_path, "w") as f:
                json.dump({"enabled": True}, f)
                
            with mock.patch.dict(os.environ, {"OPENWIKI_SLACK_USER_TOKEN": "xoxp-mock-token"}):
                res = ingest()
                assert res["status"] == "success"
                assert "Fetched 4 Slack dump(s)" in res["message"]
                
                # Check raw items generated
                raw_dir = get_connector_raw_dir("slack")
                run_id = res["runId"]
                
                assert (raw_dir / run_id / "identity.json").exists()
                assert (raw_dir / run_id / "my-messages-search.json").exists()
                assert (raw_dir / run_id / "recent-messages.json").exists()
                assert (raw_dir / run_id / "my-recent-messages.json").exists()
                
                # Verify identity
                with open(raw_dir / run_id / "identity.json", "r") as f:
                    identity = json.load(f)
                assert identity["userId"] == "U12345"
                assert identity["team"] == "Mock Team"
                
                # Verify my-recent-messages has search-message as latest
                with open(raw_dir / run_id / "my-recent-messages.json", "r") as f:
                    recent_data = json.load(f)
                assert recent_data["latestMessage"]["message"]["text"] == "Search hit"
                assert recent_data["source"] == "search.messages"
