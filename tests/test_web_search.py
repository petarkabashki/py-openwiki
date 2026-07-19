import json
import os
from pathlib import Path
from unittest import mock
import tempfile
from openwiki_py.connectors.sources.web_search import (
    normalize_search_depth,
    normalize_topic,
    normalize_time_range,
    normalize_window_hours,
    get_option_limit,
    ingest,
)
from openwiki_py.openwiki_home import (
    get_connector_config_path,
    get_connector_raw_dir,
)

def test_helpers():
    assert normalize_search_depth("basic") == "basic"
    assert normalize_search_depth("advanced") == "advanced"
    assert normalize_search_depth(None) == "basic"
    
    assert normalize_topic("news") == "news"
    assert normalize_topic("general") == "general"
    assert normalize_topic(None) == "general"
    
    assert normalize_time_range("day") == "day"
    assert normalize_time_range("invalid") is None
    
    assert normalize_window_hours(24) == 24
    assert normalize_window_hours(None) is None
    
    assert get_option_limit(5, 10) == 5
    assert get_option_limit(None, None) == 5

def test_web_search_connector_skipped_when_disabled():
    with tempfile.TemporaryDirectory() as tmpdir:
        with mock.patch("openwiki_py.openwiki_home.openwiki_home_dir", Path(tmpdir)):
            config_path = get_connector_config_path("web-search")
            config_path.parent.mkdir(parents=True, exist_ok=True)
            with open(config_path, "w") as f:
                json.dump({"enabled": False}, f)
                
            res = ingest()
            assert res["status"] == "skipped"
            assert "connector is not enabled" in res["message"]

def test_web_search_connector_error_when_api_key_missing():
    with tempfile.TemporaryDirectory() as tmpdir:
        with mock.patch("openwiki_py.openwiki_home.openwiki_home_dir", Path(tmpdir)):
            config_path = get_connector_config_path("web-search")
            config_path.parent.mkdir(parents=True, exist_ok=True)
            with open(config_path, "w") as f:
                json.dump({"enabled": True}, f)
                
            with mock.patch.dict(os.environ, {}):
                if "TAVILY_API_KEY" in os.environ:
                    del os.environ["TAVILY_API_KEY"]
                res = ingest()
                assert res["status"] == "error"
                assert "TAVILY_API_KEY is required" in res["message"]

def test_web_search_connector_skipped_when_no_queries():
    with tempfile.TemporaryDirectory() as tmpdir:
        with mock.patch("openwiki_py.openwiki_home.openwiki_home_dir", Path(tmpdir)):
            config_path = get_connector_config_path("web-search")
            config_path.parent.mkdir(parents=True, exist_ok=True)
            with open(config_path, "w") as f:
                json.dump({"enabled": True, "queries": []}, f)
                
            with mock.patch.dict(os.environ, {"TAVILY_API_KEY": "mock-tavily-key"}):
                res = ingest()
                assert res["status"] == "skipped"
                assert "No web search queries configured" in res["message"]

@mock.patch("openwiki_py.connectors.sources.web_search.invoke_tavily_search")
def test_web_search_connector_ingestion_success(mock_search):
    mock_search.return_value = {
        "answer": "Yes, python is an interpreted programming language.",
        "results": [
            {"title": "Python Overview", "url": "https://python.org"}
        ]
    }
    
    with tempfile.TemporaryDirectory() as tmpdir:
        home_path = Path(tmpdir)
        with mock.patch("openwiki_py.openwiki_home.openwiki_home_dir", home_path):
            config_path = get_connector_config_path("web-search")
            config_path.parent.mkdir(parents=True, exist_ok=True)
            with open(config_path, "w") as f:
                json.dump({
                    "enabled": True,
                    "queries": ["python"],
                }, f)
                
            with mock.patch.dict(os.environ, {"TAVILY_API_KEY": "mock-tavily-key"}):
                res = ingest()
                assert res["status"] == "success"
                assert "Fetched Tavily results for 1 web search queries" in res["message"]
                
                raw_dir = get_connector_raw_dir("web-search")
                run_id = res["runId"]
                assert (raw_dir / run_id / "web-search-results.json").exists()
                
                with open(raw_dir / run_id / "web-search-results.json", "r") as f:
                    data = json.load(f)
                
                assert data["queryCount"] == 1
                assert data["results"][0]["query"] == "python"
                assert "Python Overview" in data["results"][0]["response"]["results"][0]["title"]
