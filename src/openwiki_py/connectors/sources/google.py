import os
import re
import datetime
import requests
from typing import Any, Dict, List, Optional, Tuple
from openwiki_py.auth.tokens import get_oauth_access_token, refresh_oauth_access_token
from openwiki_py.connectors.io import (
    create_run_id,
    read_connector_config,
    read_connector_state,
    update_state_with_run,
    write_connector_state,
    write_raw_json,
)

GMAIL_API_BASE_URL = "https://gmail.googleapis.com/gmail/v1"
DEFAULT_METADATA_HEADERS = [
    "From",
    "To",
    "Cc",
    "Bcc",
    "Subject",
    "Date",
    "Message-ID",
]

def clamp(val: Optional[int], min_val: int, max_val: int) -> int:
    if val is None:
        return min_val
    try:
        parsed = int(val)
        return max(min_val, min(max_val, parsed))
    except ValueError:
        return min_val

def strip_gmail_date_operators(query: str) -> str:
    pattern = re.compile(r"^(?:newer_than|older_than|newer|older|after|before):.+", re.IGNORECASE)
    tokens = query.split()
    filtered = [t for t in tokens if not pattern.match(t)]
    return " ".join(filtered).strip()

def get_gmail_query(query: Optional[str]) -> str:
    normalized = query.strip() if query else ""
    return normalized if normalized else "newer_than:1d"

def normalize_window_hours(window_hours: Optional[int]) -> Optional[int]:
    if window_hours is None:
        return None
    try:
        val = int(window_hours)
        return max(1, min(168, val))
    except ValueError:
        return None

def get_windowed_gmail_query(query: Optional[str], window_hours: Optional[int]) -> str:
    normalized_query = get_gmail_query(query)
    hours = normalize_window_hours(window_hours)
    
    if hours is None:
        return normalized_query
        
    window_query = f"newer_than:{max(1, int(hours / 24.0))}d"
    base_query = strip_gmail_date_operators(normalized_query)
    
    return f"{base_query} {window_query}".strip() if base_query else window_query

def fetch_gmail(access_token: str, endpoint_path: str, params: Dict[str, Any], repeated_params: List[Tuple[str, str]]) -> requests.Response:
    url = f"{GMAIL_API_BASE_URL}{endpoint_path}"
    headers = {
        "Authorization": f"Bearer {access_token}"
    }
    
    # Process params
    query_params = []
    for k, v in params.items():
        if v is not None and v != "":
            query_params.append((k, str(v)))
            
    for k, v in repeated_params:
        query_params.append((k, v))
        
    return requests.get(url, params=query_params, headers=headers)

def parse_gmail_response(res: requests.Response) -> Any:
    if not res.ok:
        raise RuntimeError(f"Gmail API request failed: {res.status_code} {res.text}")
    return res.json()

def gmail_api(access_token: str, endpoint_path: str, params: Dict[str, Any], repeated_params: List[Tuple[str, str]]) -> Any:
    res = fetch_gmail(access_token, endpoint_path, params, repeated_params)
    if res.status_code != 401:
        return parse_gmail_response(res)
        
    refreshed_token = refresh_oauth_access_token("gmail")
    retry_res = fetch_gmail(refreshed_token, endpoint_path, params, repeated_params)
    return parse_gmail_response(retry_res)

def list_gmail_messages(access_token: str, options: Dict[str, Any]) -> Dict[str, Any]:
    message_refs: List[Dict[str, Any]] = []
    pages = []
    page_token = None
    max_messages = options.get("maxMessages", 100)
    
    while len(message_refs) < max_messages:
        page_size = min(
            clamp(options.get("pageSize"), 1, 500),
            max_messages - len(message_refs)
        )
        
        params = {
            "includeSpamTrash": "true" if options.get("includeSpamTrash") else "false",
            "maxResults": str(page_size),
            "q": get_gmail_query(options.get("query")),
        }
        if page_token:
            params["pageToken"] = page_token
            
        repeated = []
        labels = options.get("labelIds") or []
        for label_id in labels:
            if label_id.strip():
                repeated.append(("labelIds", label_id.strip()))
                
        page = gmail_api(access_token, "/users/me/messages", params, repeated)
        page_messages = page.get("messages") or []
        
        message_refs.extend(page_messages)
        pages.append({
            "messageCount": len(page_messages),
            "resultSizeEstimate": page.get("resultSizeEstimate"),
        })
        
        page_token = page.get("nextPageToken")
        if not page_token or len(page_messages) == 0:
            break
            
    return {
        "messageRefs": message_refs[:max_messages],
        "pages": pages
    }

def get_gmail_message(access_token: str, message_id: str, options: Dict[str, Any]) -> Any:
    format_opt = options.get("format", "full")
    params = {
        "format": format_opt
    }
    repeated = []
    if format_opt == "metadata":
        headers = options.get("metadataHeaders") or []
        for header in headers:
            if header.strip():
                repeated.append(("metadataHeaders", header.strip()))
                
    return gmail_api(
        access_token,
        f"/users/me/messages/{message_id}",
        params,
        repeated
    )

def ingest(options: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    if options is None:
        options = {}
        
    run_id = create_run_id()
    config = read_connector_config("google", {
        "enabled": True,
        "format": "full",
        "includeSpamTrash": False,
        "labelIds": [],
        "maxMessages": 100,
        "metadataHeaders": DEFAULT_METADATA_HEADERS,
        "pageSize": 100,
        "query": "newer_than:1d",
    })
    
    # Merge option overrides
    config.update(options.get("connectorConfig", {}))
    state = read_connector_state("google")
    
    warnings: List[str] = []
    raw_files: List[str] = []
    
    # Check if enabled
    if not config.get("enabled"):
        return {
            "connectorId": "google",
            "message": "Google / Gmail connector is not enabled. Set enabled=true in ~/.openwiki/connectors/google/config.json.",
            "rawFiles": raw_files,
            "runId": run_id,
            "statePath": "~/.openwiki/connectors/google/state.json",
            "status": "skipped",
            "warnings": warnings,
        }
        
    if not os.environ.get("OPENWIKI_GMAIL_ACCESS_TOKEN") or not os.environ.get("OPENWIKI_GMAIL_REFRESH_TOKEN"):
        return {
            "connectorId": "google",
            "message": "OPENWIKI_GMAIL_ACCESS_TOKEN and OPENWIKI_GMAIL_REFRESH_TOKEN are required for Gmail ingestion.",
            "rawFiles": raw_files,
            "runId": run_id,
            "statePath": "~/.openwiki/connectors/google/state.json",
            "status": "skipped",
            "warnings": warnings,
        }
        
    access_token = get_oauth_access_token("gmail")
    message_limit = clamp(options.get("limit") or config.get("maxMessages"), 1, 500)
    query = get_windowed_gmail_query(config.get("query"), options.get("windowHours"))
    
    list_result = list_gmail_messages(access_token, {
        "includeSpamTrash": config.get("includeSpamTrash"),
        "labelIds": config.get("labelIds"),
        "maxMessages": message_limit,
        "pageSize": config.get("pageSize"),
        "query": query,
    })
    
    format_opt = config.get("format", "full")
    if format_opt not in ("full", "metadata", "minimal"):
        format_opt = "full"
        
    messages = []
    for ref in list_result["messageRefs"]:
        msg_id = ref.get("id")
        if not msg_id:
            continue
        try:
            msg = get_gmail_message(access_token, msg_id, {
                "format": format_opt,
                "metadataHeaders": config.get("metadataHeaders"),
            })
            messages.append(msg)
        except Exception as e:
            warnings.append(f"{msg_id}: {str(e)}")
            
    raw_files.append(
        write_raw_json("google", run_id, "gmail-messages.json", {
            "fetchedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "format": format_opt,
            "includeSpamTrash": bool(config.get("includeSpamTrash")),
            "labelIds": [x.strip() for x in config.get("labelIds", []) if x.strip()],
            "listPages": list_result["pages"],
            "maxMessages": message_limit,
            "messageCount": len(messages),
            "messages": messages,
            "query": query,
            "windowHours": normalize_window_hours(options.get("windowHours")),
        })
    )
    
    next_state = update_state_with_run(state, {
        "at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "rawFiles": raw_files,
        "runId": run_id,
        "status": "success" if raw_files else "skipped",
        "warnings": warnings,
    })
    write_connector_state("google", next_state)
    
    return {
        "connectorId": "google",
        "message": f"Fetched {len(messages)} Gmail message(s).",
        "rawFiles": raw_files,
        "runId": run_id,
        "statePath": "~/.openwiki/connectors/google/state.json",
        "status": "success" if raw_files else "skipped",
        "warnings": warnings,
    }

def create_gmail_connector() -> Dict[str, Any]:
    return {
        "backend": "direct-api",
        "description": "Fetches recent Gmail messages through the Gmail API with OAuth user credentials.",
        "displayName": "Google / Gmail",
        "id": "google",
        "requiredEnv": [
            "OPENWIKI_GMAIL_ACCESS_TOKEN",
            "OPENWIKI_GMAIL_REFRESH_TOKEN",
        ],
        "supportsAgenticDiscovery": False,
        "ingest": ingest,
    }
