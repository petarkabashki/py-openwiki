import json
import os
from pathlib import Path
from unittest import mock
import tempfile
from openwiki_py.connectors.sources.google import (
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

def test_gmail_connector_skipped_when_disabled():
    with tempfile.TemporaryDirectory() as tmpdir:
        with mock.patch("openwiki_py.openwiki_home.openwiki_home_dir", Path(tmpdir)):
            config_path = get_connector_config_path("google")
            config_path.parent.mkdir(parents=True, exist_ok=True)
            with open(config_path, "w") as f:
                json.dump({"enabled": False}, f)
                
            res = ingest()
            assert res["status"] == "skipped"
            assert "Google / Gmail connector is not enabled" in res["message"]

def test_gmail_connector_skipped_when_tokens_missing():
    with tempfile.TemporaryDirectory() as tmpdir:
        with mock.patch("openwiki_py.openwiki_home.openwiki_home_dir", Path(tmpdir)):
            config_path = get_connector_config_path("google")
            config_path.parent.mkdir(parents=True, exist_ok=True)
            with open(config_path, "w") as f:
                json.dump({"enabled": True}, f)
                
            with mock.patch.dict(os.environ, {}):
                if "OPENWIKI_GMAIL_ACCESS_TOKEN" in os.environ:
                    del os.environ["OPENWIKI_GMAIL_ACCESS_TOKEN"]
                if "OPENWIKI_GMAIL_REFRESH_TOKEN" in os.environ:
                    del os.environ["OPENWIKI_GMAIL_REFRESH_TOKEN"]
                res = ingest()
                assert res["status"] == "skipped"
                assert "OPENWIKI_GMAIL_ACCESS_TOKEN and OPENWIKI_GMAIL_REFRESH_TOKEN are required" in res["message"]

@mock.patch("openwiki_py.connectors.sources.google.gmail_api")
@mock.patch("openwiki_py.connectors.sources.google.get_oauth_access_token")
def test_gmail_connector_ingestion_success(mock_get_token, mock_api):
    mock_get_token.return_value = "mock-token"
    
    def side_effect(token, method, params, repeated):
        if method == "/users/me/messages" and "q" in params:
            return {
                "messages": [
                    {"id": "msg-123", "threadId": "thread-123"}
                ],
                "resultSizeEstimate": 1
            }
        elif method == "/users/me/messages/msg-123":
            return {
                "id": "msg-123",
                "snippet": "Hello world from Gmail"
            }
        return {}
        
    mock_api.side_effect = side_effect
    
    with tempfile.TemporaryDirectory() as tmpdir:
        home_path = Path(tmpdir)
        with mock.patch("openwiki_py.openwiki_home.openwiki_home_dir", home_path):
            config_path = get_connector_config_path("google")
            config_path.parent.mkdir(parents=True, exist_ok=True)
            with open(config_path, "w") as f:
                json.dump({"enabled": True}, f)
                
            env_mock = {
                "OPENWIKI_GMAIL_ACCESS_TOKEN": "mock-access-token",
                "OPENWIKI_GMAIL_REFRESH_TOKEN": "mock-refresh-token",
            }
            with mock.patch.dict(os.environ, env_mock):
                res = ingest()
                assert res["status"] == "success"
                assert "Fetched 1 Gmail message" in res["message"]
                
                raw_dir = get_connector_raw_dir("google")
                run_id = res["runId"]
                assert (raw_dir / run_id / "gmail-messages.json").exists()
                
                with open(raw_dir / run_id / "gmail-messages.json", "r") as f:
                    data = json.load(f)
                assert data["messageCount"] == 1
                assert data["messages"][0]["snippet"] == "Hello world from Gmail"
