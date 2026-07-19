import os
import datetime
import requests
from typing import Any, Dict, List, Optional
from openwiki_py.auth.tokens import get_oauth_access_token
from openwiki_py.connectors.io import (
    create_run_id,
    read_connector_config,
    read_connector_state,
    update_state_with_run,
    write_connector_state,
    write_raw_json,
)

X_API_BASE_URL = "https://api.x.com/2"
DEFAULT_STREAMS = [
    "home_timeline",
    "user_posts",
    "mentions",
    "bookmarks",
    "list_posts",
]

def is_x_stream(value: str) -> bool:
    return value in DEFAULT_STREAMS

def normalize_streams(option_streams: Optional[List[str]], config_streams: Optional[List[str]]) -> List[str]:
    requested = option_streams if option_streams else config_streams
    streams = requested if requested else DEFAULT_STREAMS
    return [s for s in streams if is_x_stream(s)]

def normalize_window_hours(window_hours: Optional[int]) -> Optional[int]:
    if window_hours is None:
        return None
    try:
        val = int(window_hours)
        return max(1, min(168, val))
    except ValueError:
        return None

def get_window_start_time(window_hours: Optional[int]) -> Optional[str]:
    hours = normalize_window_hours(window_hours)
    if hours is None:
        return None
    dt = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=hours)
    return dt.isoformat().replace("+00:00", "Z")

def remove_empty_values(values: Dict[str, Any]) -> Dict[str, str]:
    return {k: str(v) for k, v in values.items() if v is not None and str(v) != ""}

def get_newest_id(pages: List[Dict[str, Any]]) -> Optional[str]:
    for page in pages:
        meta = page.get("meta") or {}
        newest_id = meta.get("newest_id")
        if newest_id:
            return str(newest_id)
    return None

def get_nested_string(value: Any, path: List[str]) -> Optional[str]:
    current = value
    for part in path:
        if current is None or not isinstance(current, dict) or part not in current:
            return None
        current = current[part]
    return str(current) if isinstance(current, (str, int, float)) else None

def get_default_tweet_params() -> Dict[str, str]:
    return {
        "expansions": "author_id,attachments.media_keys,referenced_tweets.id",
        "media.fields": "alt_text,duration_ms,height,media_key,preview_image_url,public_metrics,type,url,width",
        "tweet.fields": "attachments,author_id,created_at,entities,id,lang,note_tweet,public_metrics,referenced_tweets,text",
        "user.fields": "created_at,description,id,name,profile_image_url,public_metrics,url,username,verified",
    }

def fetch_x(access_token: str, endpoint_path: str, params: Dict[str, Any]) -> Dict[str, Any]:
    url = f"{X_API_BASE_URL}{endpoint_path}"
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Accept": "application/json",
    }
    
    query_params = remove_empty_values(params)
    res = requests.get(url, params=query_params, headers=headers)
    if not res.ok:
        raise RuntimeError(f"X API request failed: {res.status_code} {res.text}")
    return res.json()

def fetch_authenticated_user_id(access_token: str) -> str:
    res = fetch_x(access_token, "/users/me", {})
    user_id = get_nested_string(res, ["data", "id"])
    if not user_id:
        raise RuntimeError("Could not resolve authenticated X user ID from /2/users/me.")
    return user_id

def fetch_paginated_x(access_token: str, endpoint_path: str, incremental_params: Dict[str, Any], max_pages: int = 2) -> List[Dict[str, Any]]:
    pages = []
    pagination_token = None
    
    limit_pages = max(1, max_pages)
    for _ in range(limit_pages):
        params = {
            **get_default_tweet_params(),
            **incremental_params,
            "max_results": "100",
        }
        if pagination_token:
            params["pagination_token"] = pagination_token
            
        page = fetch_x(access_token, endpoint_path, params)
        pages.append(page)
        
        meta = page.get("meta") or {}
        pagination_token = meta.get("next_token")
        if not pagination_token:
            break
            
    return pages

def get_stream_path(stream: str, user_id: str) -> str:
    if stream == "home_timeline":
        return f"/users/{user_id}/timelines/reverse_chronological"
    elif stream == "user_posts":
        return f"/users/{user_id}/tweets"
    elif stream == "mentions":
        return f"/users/{user_id}/mentions"
    # bookmarks
    return f"/users/{user_id}/bookmarks"

def ingest(options: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    if options is None:
        options = {}
        
    run_id = create_run_id()
    config = read_connector_config("x", {
        "enabled": False,
        "listIds": [],
        "maxPagesPerStream": 2,
        "streams": DEFAULT_STREAMS,
    })
    
    # Merge option overrides
    config.update(options.get("connectorConfig", {}))
    state = read_connector_state("x")
    
    warnings: List[str] = []
    raw_files: List[str] = []
    
    if not config.get("enabled"):
        return {
            "connectorId": "x",
            "message": "X connector is not enabled. Configure ~/.openwiki/connectors/x/config.json and set OPENWIKI_X_ACCESS_TOKEN in ~/.openwiki/.env.",
            "rawFiles": raw_files,
            "runId": run_id,
            "statePath": "~/.openwiki/connectors/x/state.json",
            "status": "skipped",
            "warnings": warnings,
        }
        
    if not os.environ.get("OPENWIKI_X_ACCESS_TOKEN"):
        return {
            "connectorId": "x",
            "message": "OPENWIKI_X_ACCESS_TOKEN is required for X ingestion.",
            "rawFiles": raw_files,
            "runId": run_id,
            "statePath": "~/.openwiki/connectors/x/state.json",
            "status": "error",
            "warnings": warnings,
        }
        
    access_token = get_oauth_access_token("x")
    streams = normalize_streams(options.get("streams"), config.get("streams"))
    
    try:
        user_id = config.get("userId") or fetch_authenticated_user_id(access_token)
    except Exception as e:
        return {
            "connectorId": "x",
            "message": f"Failed to resolve X user ID: {str(e)}",
            "rawFiles": raw_files,
            "runId": run_id,
            "statePath": "~/.openwiki/connectors/x/state.json",
            "status": "error",
            "warnings": [str(e)],
        }
        
    latest_ids = dict(state.get("latestIds") or {})
    start_time = get_window_start_time(options.get("windowHours"))
    
    max_pages = config.get("maxPagesPerStream", 2)
    
    for stream in streams:
        if stream == "list_posts":
            lists = config.get("listIds") or []
            for list_id in lists:
                if not list_id:
                    continue
                key = f"list_posts:{list_id}"
                try:
                    pages = fetch_paginated_x(
                        access_token,
                        f"/lists/{list_id}/tweets",
                        {
                            "since_id": latest_ids.get(key),
                            "start_time": start_time,
                        },
                        max_pages
                    )
                    newest = get_newest_id(pages)
                    if newest:
                        latest_ids[key] = newest
                    raw_files.append(
                        write_raw_json("x", run_id, f"list-{list_id}.json", {
                            "fetchedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                            "listId": list_id,
                            "pages": pages,
                            "stream": stream,
                            "windowHours": normalize_window_hours(options.get("windowHours")),
                        })
                    )
                except Exception as e:
                    warnings.append(f"list {list_id}: {str(e)}")
            continue
            
        key = stream
        try:
            inc_params = {
                "since_id": latest_ids.get(key),
                "start_time": start_time,
            }
            if stream == "bookmarks":
                # Bookmarks API does not support start_time/since_id
                inc_params = {}
                
            pages = fetch_paginated_x(
                access_token,
                get_stream_path(stream, user_id),
                inc_params,
                max_pages
            )
            newest = get_newest_id(pages)
            if newest:
                latest_ids[key] = newest
            raw_files.append(
                write_raw_json("x", run_id, f"{stream}.json", {
                    "fetchedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                    "pages": pages,
                    "stream": stream,
                    "userId": user_id,
                    "windowHours": normalize_window_hours(options.get("windowHours")),
                })
            )
        except Exception as e:
            warnings.append(f"{stream}: {str(e)}")
            
    next_state = update_state_with_run(
        {
            **state,
            "latestIds": remove_empty_values(latest_ids),
        },
        {
            "at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "rawFiles": raw_files,
            "runId": run_id,
            "status": "success" if raw_files else "skipped",
            "warnings": warnings,
        }
    )
    write_connector_state("x", next_state)
    
    return {
        "connectorId": "x",
        "message": f"Fetched {len(raw_files)} X stream dump(s).",
        "rawFiles": raw_files,
        "runId": run_id,
        "statePath": "~/.openwiki/connectors/x/state.json",
        "status": "success" if raw_files else "skipped",
        "warnings": warnings,
    }

def create_x_connector() -> Dict[str, Any]:
    return {
        "backend": "direct-api",
        "description": "Fetches X/Twitter user timelines, mentions, list posts, and bookmarks through X API v2 with OAuth user context.",
        "displayName": "X / Twitter",
        "id": "x",
        "requiredEnv": ["OPENWIKI_X_ACCESS_TOKEN"],
        "supportsAgenticDiscovery": False,
        "ingest": ingest,
    }
