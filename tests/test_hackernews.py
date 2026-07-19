import json
from pathlib import Path
from unittest import mock
import tempfile
from openwiki_py.connectors.sources.hackernews import (
    normalize_feeds,
    normalize_string_array,
    normalize_window_hours,
    get_option_limit,
    ingest,
)
from openwiki_py.openwiki_home import (
    get_connector_config_path,
    get_connector_raw_dir,
)

def test_helper_normalizations():
    assert normalize_feeds(None, None) == ["top", "new"]
    assert normalize_feeds(["top"], ["new"]) == ["top"]
    assert normalize_feeds(["invalid"], None) == []
    
    assert normalize_string_array(["a", " ", "", "b"]) == ["a", "b"]
    assert normalize_string_array(None) == []
    
    assert normalize_window_hours(24) == 24
    assert normalize_window_hours(None) is None
    
    assert get_option_limit(5, 10, 100) == 5
    assert get_option_limit(None, None, 100) == 100

def test_hn_connector_skipped_when_disabled():
    with tempfile.TemporaryDirectory() as tmpdir:
        with mock.patch("openwiki_py.openwiki_home.openwiki_home_dir", Path(tmpdir)):
            config_path = get_connector_config_path("hackernews")
            config_path.parent.mkdir(parents=True, exist_ok=True)
            with open(config_path, "w") as f:
                json.dump({"enabled": False}, f)
                
            res = ingest()
            assert res["status"] == "skipped"
            assert "Hacker News connector is not enabled" in res["message"]

@mock.patch("openwiki_py.connectors.sources.hackernews.search_hackernews")
@mock.patch("openwiki_py.connectors.sources.hackernews.hn_firebase_api")
def test_hn_connector_ingestion_success(mock_firebase, mock_search):
    # Setup firebase api responses
    def firebase_side_effect(endpoint):
        if endpoint == "/topstories.json":
            return [101, 102]
        elif endpoint == "/newstories.json":
            return [201]
        elif endpoint == "/item/101.json":
            return {"id": 101, "title": "Top story 101", "time": 1600000000}
        elif endpoint == "/item/102.json":
            return {"id": 102, "title": "Top story 102", "time": 1600000000}
        elif endpoint == "/item/201.json":
            return {"id": 201, "title": "New story 201", "time": 1600000000}
        return None
        
    mock_firebase.side_effect = firebase_side_effect
    
    # Setup search algolia response
    mock_search.return_value = {
        "hits": [
            {"title": "Search Match 1", "author": "user1"}
        ],
        "nbHits": 1
    }
    
    with tempfile.TemporaryDirectory() as tmpdir:
        home_path = Path(tmpdir)
        with mock.patch("openwiki_py.openwiki_home.openwiki_home_dir", home_path):
            config_path = get_connector_config_path("hackernews")
            config_path.parent.mkdir(parents=True, exist_ok=True)
            with open(config_path, "w") as f:
                json.dump({
                    "enabled": True,
                    "feeds": ["top", "new"],
                    "queries": ["python"],
                }, f)
                
            res = ingest()
            assert res["status"] == "success"
            assert "Fetched 2 Hacker News feed(s) and 1 search queries" in res["message"]
            
            raw_dir = get_connector_raw_dir("hackernews")
            run_id = res["runId"]
            assert (raw_dir / run_id / "hackernews-results.json").exists()
            
            with open(raw_dir / run_id / "hackernews-results.json", "r") as f:
                data = json.load(f)
            
            # Verify feed data
            feeds = data["feeds"]
            assert len(feeds) == 2
            assert feeds[0]["feed"] == "top"
            assert len(feeds[0]["items"]) == 2
            assert feeds[0]["items"][0]["title"] == "Top story 101"
            
            # Verify search queries
            queries = data["queryResults"]
            assert len(queries) == 1
            assert queries[0]["query"] == "python"
            assert queries[0]["response"]["hits"][0]["title"] == "Search Match 1"
