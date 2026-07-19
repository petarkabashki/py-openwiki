import json
import os
from pathlib import Path
from unittest import mock
import tempfile

from openwiki_py.connectors.sources.x import (
    normalize_streams,
    normalize_window_hours,
    remove_empty_values,
    get_newest_id,
    get_nested_string,
    ingest,
)
from openwiki_py.openwiki_home import (
    get_connector_config_path,
    get_connector_raw_dir,
)

def test_helpers():
    assert normalize_streams(None, None) == ["home_timeline", "user_posts", "mentions", "bookmarks", "list_posts"]
    assert normalize_streams(["home_timeline"], ["user_posts"]) == ["home_timeline"]
    assert normalize_streams(["invalid"], None) == []
    
    assert normalize_window_hours(24) == 24
    assert normalize_window_hours(None) is None
    
    assert remove_empty_values({"a": "val", "b": "", "c": None}) == {"a": "val"}
    
    assert get_newest_id([
        {"meta": {"newest_id": "123"}},
        {"meta": {}}
    ]) == "123"
    assert get_newest_id([{"meta": {}}]) is None
    
    assert get_nested_string({"data": {"id": "100"}}, ["data", "id"]) == "100"
    assert get_nested_string({"data": {}}, ["data", "id"]) is None

def test_x_connector_skipped_when_disabled():
    with tempfile.TemporaryDirectory() as tmpdir:
        with mock.patch("openwiki_py.openwiki_home.openwiki_home_dir", Path(tmpdir)):
            config_path = get_connector_config_path("x")
            config_path.parent.mkdir(parents=True, exist_ok=True)
            with open(config_path, "w") as f:
                json.dump({"enabled": False}, f)
                
            res = ingest()
            assert res["status"] == "skipped"
            assert "connector is not enabled" in res["message"]

def test_x_connector_error_when_token_missing():
    with tempfile.TemporaryDirectory() as tmpdir:
        with mock.patch("openwiki_py.openwiki_home.openwiki_home_dir", Path(tmpdir)):
            config_path = get_connector_config_path("x")
            config_path.parent.mkdir(parents=True, exist_ok=True)
            with open(config_path, "w") as f:
                json.dump({"enabled": True}, f)
                
            with mock.patch.dict(os.environ, {}):
                if "OPENWIKI_X_ACCESS_TOKEN" in os.environ:
                    del os.environ["OPENWIKI_X_ACCESS_TOKEN"]
                res = ingest()
                assert res["status"] == "error"
                assert "OPENWIKI_X_ACCESS_TOKEN is required" in res["message"]

@mock.patch("openwiki_py.connectors.sources.x.fetch_x")
@mock.patch("openwiki_py.connectors.sources.x.get_oauth_access_token")
def test_x_connector_ingestion_success(mock_get_token, mock_fetch):
    mock_get_token.return_value = "mock-token"
    
    def fetch_side_effect(token, path, params):
        if path == "/users/me":
            return {"data": {"id": "user-12345"}}
        elif "/timelines/reverse_chronological" in path:
            return {
                "data": [{"id": "tweet-1", "text": "reverse chron tweet"}],
                "meta": {"newest_id": "tweet-1"}
            }
        elif "/tweets" in path:
            return {
                "data": [{"id": "tweet-2", "text": "user tweet"}],
                "meta": {"newest_id": "tweet-2"}
            }
        elif "/mentions" in path:
            return {
                "data": [{"id": "tweet-3", "text": "mention tweet"}],
                "meta": {"newest_id": "tweet-3"}
            }
        elif "/bookmarks" in path:
            return {
                "data": [{"id": "tweet-4", "text": "bookmark tweet"}],
                "meta": {"newest_id": "tweet-4"}
            }
        elif "/tweets" in path or "/lists/" in path:
            return {
                "data": [{"id": "tweet-5", "text": "list tweet"}],
                "meta": {"newest_id": "tweet-5"}
            }
        return {}
        
    mock_fetch.side_effect = fetch_side_effect
    
    with tempfile.TemporaryDirectory() as tmpdir:
        home_path = Path(tmpdir)
        with mock.patch("openwiki_py.openwiki_home.openwiki_home_dir", home_path):
            config_path = get_connector_config_path("x")
            config_path.parent.mkdir(parents=True, exist_ok=True)
            with open(config_path, "w") as f:
                json.dump({
                    "enabled": True,
                    "streams": ["home_timeline", "user_posts"],
                }, f)
                
            env_mock = {
                "OPENWIKI_X_ACCESS_TOKEN": "mock-token"
            }
            with mock.patch.dict(os.environ, env_mock):
                res = ingest()
                assert res["status"] == "success"
                assert "Fetched 2 X stream dump(s)" in res["message"]
                
                raw_dir = get_connector_raw_dir("x")
                run_id = res["runId"]
                assert (raw_dir / run_id / "home_timeline.json").exists()
                assert (raw_dir / run_id / "user_posts.json").exists()
                
                with open(raw_dir / run_id / "home_timeline.json", "r") as f:
                    data = json.load(f)
                assert data["pages"][0]["data"][0]["text"] == "reverse chron tweet"
