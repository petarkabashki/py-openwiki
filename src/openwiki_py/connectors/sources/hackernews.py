import time
import datetime
import requests
from typing import Any, Dict, List, Optional
from openwiki_py.connectors.io import (
    create_run_id,
    read_connector_config,
    read_connector_state,
    update_state_with_run,
    write_connector_state,
    write_raw_json,
)

HN_FIREBASE_BASE_URL = "https://hacker-news.firebaseio.com/v0"
HN_ALGOLIA_SEARCH_URL = "https://hn.algolia.com/api/v1/search_by_date"
DEFAULT_FEEDS = ["top", "new"]

def is_hackernews_feed(value: str) -> bool:
    return value in ("ask", "best", "job", "new", "show", "top")

def normalize_feeds(option_feeds: Optional[List[str]], config_feeds: Optional[List[str]]) -> List[str]:
    feeds = option_feeds if option_feeds else config_feeds
    requested = feeds if feeds else DEFAULT_FEEDS
    return [f for f in requested if is_hackernews_feed(f)]

def normalize_string_array(val: Any) -> List[str]:
    if not isinstance(val, list):
        return []
    return [str(x).strip() for x in val if x and str(x).strip()]

def normalize_window_hours(window_hours: Optional[int]) -> Optional[int]:
    if window_hours is None:
        return None
    try:
        val = int(window_hours)
        return max(1, min(168, val))
    except ValueError:
        return None

def get_option_limit(option_limit: Optional[int], config_limit: Optional[int], max_val: int) -> int:
    limit = option_limit if option_limit is not None else (config_limit if config_limit is not None else max_val)
    try:
        parsed = int(limit)
        return max(1, min(max_val, parsed))
    except ValueError:
        return max_val

def hn_firebase_api(endpoint_path: str) -> Any:
    url = f"{HN_FIREBASE_BASE_URL}{endpoint_path}"
    res = requests.get(url)
    if not res.ok:
        raise RuntimeError(f"Hacker News API request failed: {res.status_code}")
    return res.json()

def search_hackernews(query: str, earliest_unix_time: Optional[int], hits_per_page: int, tags: List[str]) -> Dict[str, Any]:
    params: Dict[str, Any] = {
        "query": query,
        "hitsPerPage": str(hits_per_page),
    }
    if tags:
        params["tags"] = ",".join(tags)
    if earliest_unix_time is not None:
        params["numericFilters"] = f"created_at_i>{earliest_unix_time}"
        
    res = requests.get(HN_ALGOLIA_SEARCH_URL, params=params)
    if not res.ok:
        raise RuntimeError(f"Hacker News search request failed: {res.status_code}")
    return res.json()

def ingest(options: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    if options is None:
        options = {}
        
    run_id = create_run_id()
    config = read_connector_config("hackernews", {
        "enabled": True,
        "feeds": DEFAULT_FEEDS,
        "maxItemsPerFeed": 30,
        "maxResultsPerQuery": 20,
        "queries": [],
        "queryTags": ["story"],
    })
    
    # Merge option overrides
    config.update(options.get("connectorConfig", {}))
    state = read_connector_state("hackernews")
    
    warnings: List[str] = []
    raw_files: List[str] = []
    
    if not config.get("enabled"):
        return {
            "connectorId": "hackernews",
            "message": "Hacker News connector is not enabled. Set enabled=true in ~/.openwiki/connectors/hackernews/config.json.",
            "rawFiles": raw_files,
            "runId": run_id,
            "statePath": "~/.openwiki/connectors/hackernews/state.json",
            "status": "skipped",
            "warnings": warnings,
        }
        
    feed_limit = get_option_limit(options.get("limit"), config.get("maxItemsPerFeed"), 100)
    query_limit = get_option_limit(options.get("limit"), config.get("maxResultsPerQuery"), 100)
    
    feeds = normalize_feeds(options.get("streams"), config.get("feeds"))
    window_hours = normalize_window_hours(options.get("windowHours"))
    earliest_unix_time = None if window_hours is None else int(time.time() - window_hours * 60 * 60)
    
    feed_results = []
    for feed in feeds:
        try:
            ids = hn_firebase_api(f"/{feed}stories.json")[:feed_limit]
            items = []
            for item_id in ids:
                try:
                    item = hn_firebase_api(f"/item/{item_id}.json")
                    if item:
                        item_time = item.get("time")
                        if earliest_unix_time is None or (item_time and item_time >= earliest_unix_time):
                            items.append(item)
                except Exception as e:
                    warnings.append(f"item {item_id}: {str(e)}")
            feed_results.append({
                "feed": feed,
                "ids": ids,
                "items": items,
            })
        except Exception as e:
            warnings.append(f"{feed}: {str(e)}")
            
    query_results = []
    queries = normalize_string_array(config.get("queries"))
    tags = normalize_string_array(config.get("queryTags"))
    
    for query in queries:
        try:
            res = search_hackernews(query, earliest_unix_time, query_limit, tags)
            query_results.append({
                "query": query,
                "response": res,
            })
        except Exception as e:
            warnings.append(f"{query}: {str(e)}")
            
    raw_files.append(
        write_raw_json("hackernews", run_id, "hackernews-results.json", {
            "feeds": feed_results,
            "fetchedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "instanceId": options.get("instanceId"),
            "queryResults": query_results,
            "windowHours": window_hours,
        })
    )
    
    next_state = update_state_with_run(state, {
        "at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "rawFiles": raw_files,
        "runId": run_id,
        "status": "success" if raw_files else "skipped",
        "warnings": warnings,
    })
    write_connector_state("hackernews", next_state)
    
    return {
        "connectorId": "hackernews",
        "message": f"Fetched {len(feed_results)} Hacker News feed(s) and {len(query_results)} search queries.",
        "rawFiles": raw_files,
        "runId": run_id,
        "statePath": "~/.openwiki/connectors/hackernews/state.json",
        "status": "success" if raw_files else "skipped",
        "warnings": warnings,
    }

def create_hackernews_connector() -> Dict[str, Any]:
    return {
        "backend": "direct-api",
        "description": "Fetches Hacker News feeds and query results through public Hacker News APIs.",
        "displayName": "Hacker News",
        "id": "hackernews",
        "requiredEnv": [],
        "supportsAgenticDiscovery": False,
        "ingest": ingest,
    }
