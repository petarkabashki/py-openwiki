import os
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

def normalize_string_array(value: Any) -> List[str]:
    if not isinstance(value, list):
        return []
    return [str(x).strip() for x in value if x and str(x).strip()]

def normalize_search_depth(value: Optional[str]) -> str:
    return "advanced" if value == "advanced" else "basic"

def normalize_topic(value: Optional[str]) -> str:
    return "news" if value == "news" else "general"

def normalize_time_range(value: Optional[str]) -> Optional[str]:
    if value in ("day", "month", "week", "year"):
        return value
    return None

def normalize_window_hours(window_hours: Optional[int]) -> Optional[int]:
    if window_hours is None:
        return None
    try:
        val = int(window_hours)
        return max(1, min(168, val))
    except ValueError:
        return None

def get_windowed_time_range(configured_time_range: Optional[str], window_hours: Optional[int]) -> Optional[str]:
    normalized = normalize_time_range(configured_time_range)
    if normalized:
        return normalized
        
    hours = normalize_window_hours(window_hours)
    return "day" if hours is not None and hours <= 24 else normalized

def get_option_limit(option_limit: Optional[int], config_limit: Optional[int]) -> int:
    limit = option_limit if option_limit is not None else (config_limit if config_limit is not None else 5)
    try:
        parsed = int(limit)
        return max(1, min(20, parsed))
    except ValueError:
        return 5

def invoke_tavily_search(api_key: str, query: str, config: Dict[str, Any], limit: int, time_range: Optional[str]) -> Dict[str, Any]:
    url = "https://api.tavily.com/search"
    payload: Dict[str, Any] = {
        "api_key": api_key,
        "query": query,
        "search_depth": normalize_search_depth(config.get("searchDepth")),
        "topic": normalize_topic(config.get("topic")),
        "max_results": limit,
        "include_images": bool(config.get("includeImages", False)),
        "include_answer": bool(config.get("includeAnswer", True)),
        "include_raw_content": bool(config.get("includeRawContent", False)),
        "include_domains": normalize_string_array(config.get("includeDomains")),
        "exclude_domains": normalize_string_array(config.get("excludeDomains")),
    }
    if time_range:
        payload["time_range"] = time_range
        
    res = requests.post(url, json=payload, headers={"Accept": "application/json"})
    if not res.ok:
        raise RuntimeError(f"Tavily search API failed: {res.status_code} {res.text}")
    return res.json()

def ingest(options: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    if options is None:
        options = {}
        
    run_id = create_run_id()
    config = read_connector_config("web-search", {
        "enabled": True,
        "includeAnswer": True,
        "includeImages": False,
        "includeRawContent": False,
        "maxResults": 5,
        "queries": [],
        "searchDepth": "basic",
        "topic": "general",
    })
    
    # Merge option overrides
    config.update(options.get("connectorConfig", {}))
    state = read_connector_state("web-search")
    
    warnings: List[str] = []
    raw_files: List[str] = []
    
    if not config.get("enabled"):
        return {
            "connectorId": "web-search",
            "message": "Web Search connector is not enabled. Set enabled=true in ~/.openwiki/connectors/web-search/config.json.",
            "rawFiles": raw_files,
            "runId": run_id,
            "statePath": "~/.openwiki/connectors/web-search/state.json",
            "status": "skipped",
            "warnings": warnings,
        }
        
    tavily_api_key = os.environ.get("TAVILY_API_KEY")
    if not tavily_api_key:
        return {
            "connectorId": "web-search",
            "message": "TAVILY_API_KEY is required for Web Search ingestion.",
            "rawFiles": raw_files,
            "runId": run_id,
            "statePath": "~/.openwiki/connectors/web-search/state.json",
            "status": "error",
            "warnings": warnings,
        }
        
    queries = normalize_string_array(config.get("queries"))
    if not queries:
        return {
            "connectorId": "web-search",
            "message": "No web search queries configured. Add queries to ~/.openwiki/connectors/web-search/config.json.",
            "rawFiles": raw_files,
            "runId": run_id,
            "statePath": "~/.openwiki/connectors/web-search/state.json",
            "status": "skipped",
            "warnings": warnings,
        }
        
    limit = get_option_limit(options.get("limit"), config.get("maxResults"))
    time_range = get_windowed_time_range(config.get("timeRange"), options.get("windowHours"))
    
    results = []
    for query in queries:
        try:
            res = invoke_tavily_search(tavily_api_key, query, config, limit, time_range)
            results.append({
                "query": query,
                "response": res,
            })
        except Exception as e:
            warnings.append(f"{query}: {str(e)}")
            
    raw_files.append(
        write_raw_json("web-search", run_id, "web-search-results.json", {
            "fetchedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "instanceId": options.get("instanceId"),
            "maxResults": limit,
            "queryCount": len(queries),
            "results": results,
            "searchDepth": normalize_search_depth(config.get("searchDepth")),
            "timeRange": time_range,
            "topic": normalize_topic(config.get("topic")),
            "windowHours": normalize_window_hours(options.get("windowHours")),
        })
    )
    
    next_state = update_state_with_run(state, {
        "at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "rawFiles": raw_files,
        "runId": run_id,
        "status": "success",
        "warnings": warnings,
    })
    write_connector_state("web-search", next_state)
    
    return {
        "connectorId": "web-search",
        "message": f"Fetched Tavily results for {len(queries)} web search queries.",
        "rawFiles": raw_files,
        "runId": run_id,
        "statePath": "~/.openwiki/connectors/web-search/state.json",
        "status": "success",
        "warnings": warnings,
    }

def create_web_search_connector() -> Dict[str, Any]:
    return {
        "backend": "direct-api",
        "description": "Fetches web search results with Tavily through the LangChain Tavily integration.",
        "displayName": "Web Search",
        "id": "web-search",
        "requiredEnv": ["TAVILY_API_KEY"],
        "supportsAgenticDiscovery": False,
        "ingest": ingest,
    }
