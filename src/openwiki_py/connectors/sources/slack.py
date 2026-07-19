import re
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

DEFAULT_STREAMS = ["my_messages_search", "recent_messages"]
DEFAULT_CONVERSATION_TYPES = ["public_channel", "private_channel", "im", "mpim"]

def clamp(val: Optional[int], min_val: int, max_val: int) -> int:
    if val is None:
        return min_val
    try:
        parsed = int(val)
        return max(min_val, min(max_val, parsed))
    except ValueError:
        return min_val

def slack_api(access_token: str, method: str, params: Dict[str, Any]) -> Dict[str, Any]:
    url = f"https://slack.com/api/{method}"
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/x-www-form-urlencoded",
    }
    data = {k: str(v) for k, v in params.items() if v is not None and v != ""}
    res = requests.post(url, data=data, headers=headers)
    if not res.ok:
        raise RuntimeError(f"Slack API request failed: {res.status_code}")
    body = res.json()
    if not body.get("ok", False):
        error = body.get("error", "unknown")
        needed = f"; needed={body.get('needed')}" if body.get("needed") else ""
        raise RuntimeError(f"Slack API error: {error}{needed}")
    return body

def fetch_slack_user(access_token: str, user_id: str) -> Optional[Dict[str, Any]]:
    try:
        res = slack_api(access_token, "users.info", {"user": user_id})
        return res.get("user")
    except Exception:
        return None

def fetch_conversations(access_token: str, config: Dict[str, Any]) -> Dict[str, Any]:
    max_conversations = clamp(config.get("maxConversations"), 1, 500)
    conversation_scan_limit = clamp(config.get("conversationScanLimit"), 1, 1000)
    
    types_list = config.get("conversationTypes", DEFAULT_CONVERSATION_TYPES)
    types = ",".join(t for t in types_list if t in DEFAULT_CONVERSATION_TYPES)
    
    conversations: List[Dict[str, Any]] = []
    cursor = None
    
    while len(conversations) < conversation_scan_limit:
        params = {
            "exclude_archived": "true",
            "limit": str(min(200, conversation_scan_limit - len(conversations))),
            "types": types,
        }
        if cursor:
            params["cursor"] = cursor
            
        res = slack_api(access_token, "conversations.list", params)
        channels = res.get("channels", [])
        for chan in channels:
            if chan.get("id") and not chan.get("is_archived"):
                conversations.append(chan)
                
        cursor = res.get("response_metadata", {}).get("next_cursor")
        if not cursor:
            break
            
    by_id = {}
    for chan in conversations:
        by_id[chan["id"]] = chan
    deduped = list(by_id.values())
    
    def get_updated(c):
        val = c.get("updated")
        return int(val) if val is not None else 0
        
    deduped.sort(key=get_updated, reverse=True)
    selected = deduped[:max_conversations]
    
    return {
        "conversations": selected,
        "scan": {
            "conversationScanLimit": conversation_scan_limit,
            "hasMoreAfterScan": bool(cursor),
            "maxConversations": max_conversations,
            "scannedConversationCount": len(deduped),
            "selectedConversationCount": len(selected),
            "sort": "updated_desc",
        }
    }

def fetch_recent_messages(access_token: str, config: Dict[str, Any], user_id: Optional[str]) -> Dict[str, Any]:
    conv_data = fetch_conversations(access_token, config)
    conversations = conv_data["conversations"]
    scan = conv_data["scan"]
    
    messages_per_conv = clamp(config.get("messagesPerConversation"), 1, 100)
    results = []
    user_messages = []
    
    for conv in conversations:
        cid = conv.get("id")
        if not cid:
            continue
            
        try:
            history = slack_api(access_token, "conversations.history", {
                "channel": cid,
                "limit": str(messages_per_conv)
            })
            messages = history.get("messages", [])
            
            matching = [m for m in messages if m.get("user") == user_id] if user_id else []
            for msg in matching:
                user_messages.append({
                    "conversation": {
                        "id": cid,
                        "is_im": conv.get("is_im"),
                        "is_mpim": conv.get("is_mpim"),
                        "name": conv.get("name"),
                    },
                    "message": msg
                })
                
            results.append({
                "conversation": conv,
                "messages": messages,
                "userMessages": matching
            })
        except Exception:
            pass
            
    def get_ts(m):
        ts = m["message"].get("ts")
        try:
            return float(ts) if ts else 0.0
        except ValueError:
            return 0.0
            
    user_messages.sort(key=get_ts, reverse=True)
    
    return {
        "coverage": {
            "conversationScanLimit": scan["conversationScanLimit"],
            "conversationTypes": config.get("conversationTypes", DEFAULT_CONVERSATION_TYPES),
            "hasMoreAfterScan": scan["hasMoreAfterScan"],
            "maxConversations": scan["maxConversations"],
            "messagesPerConversation": messages_per_conv,
            "note": "Bounded recent conversation history. Slack conversations are scanned first, sorted by updated timestamp descending, then the selected conversations' recent histories are fetched.",
            "scannedConversationCount": scan["scannedConversationCount"],
            "selectedConversationCount": scan["selectedConversationCount"],
            "sort": scan["sort"],
            "source": "conversations.history",
        },
        "conversations": results,
        "userMessages": user_messages
    }

def fetch_my_messages_search(access_token: str, user_id: str, config: Dict[str, Any]) -> Dict[str, Any]:
    limit = clamp(config.get("myMessagesSearchLimit"), 1, 100)
    
    if not re.match(r"^[UW][A-Z0-9]+$", user_id):
        raise ValueError("Slack auth.test returned an invalid user_id.")
        
    query = f"from:<@{user_id}>"
    res = slack_api(access_token, "search.messages", {
        "count": str(limit),
        "highlight": "false",
        "query": query,
        "sort": "timestamp",
        "sort_dir": "desc"
    })
    
    messages_payload = res.get("messages", {})
    matches = messages_payload.get("matches", []) if isinstance(messages_payload, dict) else []
    
    user_messages = []
    for msg in matches:
        chan = msg.get("channel", {})
        user_messages.append({
            "conversation": {
                "id": chan.get("id"),
                "is_im": chan.get("is_im"),
                "is_mpim": chan.get("is_mpim"),
                "name": chan.get("name"),
            },
            "message": msg
        })
        
    def get_ts(m):
        ts = m["message"].get("ts")
        try:
            return float(ts) if ts else 0.0
        except ValueError:
            return 0.0
            
    user_messages.sort(key=get_ts, reverse=True)
    
    total = messages_payload.get("total") if isinstance(messages_payload, dict) else None
    if total is None and isinstance(messages_payload, dict):
        total = messages_payload.get("paging", {}).get("total")
        
    return {
        "coverage": {
            "limit": limit,
            "note": "Slack search.messages query for the authenticated user's messages, sorted by timestamp descending.",
            "query": query,
            "resultCount": len(user_messages),
            "source": "search.messages",
            "sort": "timestamp_desc",
            "total": total,
        },
        "userMessages": user_messages
    }

def ingest(options: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    if options is None:
        options = {}
        
    run_id = create_run_id()
    config = read_connector_config("slack", {
        "assistantSearchQueries": [],
        "conversationScanLimit": 500,
        "conversationTypes": DEFAULT_CONVERSATION_TYPES,
        "enabled": False,
        "maxConversations": 50,
        "messagesPerConversation": 50,
        "myMessagesSearchLimit": 20,
        "streams": DEFAULT_STREAMS,
    })
    
    # Merge option overrides
    config.update(options.get("connectorConfig", {}))
    state = read_connector_state("slack")
    
    warnings: List[str] = []
    raw_files: List[str] = []
    
    if not config.get("enabled"):
        return {
            "connectorId": "slack",
            "message": "Slack connector is not enabled. Run openwiki auth configure slack --force to generate the direct Slack API config.",
            "rawFiles": raw_files,
            "runId": run_id,
            "statePath": "~/.openwiki/connectors/slack/state.json",
            "status": "skipped",
            "warnings": warnings,
        }
        
    import os
    if not os.environ.get("OPENWIKI_SLACK_USER_TOKEN"):
        return {
            "connectorId": "slack",
            "message": "OPENWIKI_SLACK_USER_TOKEN is required for Slack ingestion.",
            "rawFiles": raw_files,
            "runId": run_id,
            "statePath": "~/.openwiki/connectors/slack/state.json",
            "status": "error",
            "warnings": warnings,
        }
        
    access_token = get_oauth_access_token("slack")
    streams = options.get("streams") or config.get("streams") or DEFAULT_STREAMS
    
    auth = slack_api(access_token, "auth.test", {})
    user_id = auth.get("user_id")
    user = fetch_slack_user(access_token, user_id) if user_id else None
    
    raw_files.append(
        write_raw_json("slack", run_id, "identity.json", {
            "fetchedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "team": auth.get("team"),
            "teamId": auth.get("team_id"),
            "teamUrl": auth.get("url"),
            "user": user,
            "userId": user_id,
        })
    )
    
    my_messages_search = None
    my_messages_search_error = None
    recent = None
    
    if "my_messages_search" in streams:
        if user_id:
            try:
                my_messages_search = fetch_my_messages_search(access_token, user_id, config)
                raw_files.append(
                    write_raw_json("slack", run_id, "my-messages-search.json", {
                        "coverage": my_messages_search["coverage"],
                        "fetchedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                        "latestMessage": my_messages_search["userMessages"][0] if my_messages_search["userMessages"] else None,
                        "user": user,
                        "userId": user_id,
                        "userMessages": my_messages_search["userMessages"],
                    })
                )
            except Exception as e:
                my_messages_search_error = str(e)
                warnings.append(
                    f"Slack self-message search failed; falling back to bounded conversation history. {my_messages_search_error}"
                )
        else:
            warnings.append(
                "Slack self-message search was skipped because auth.test did not return a user_id."
            )
            
    if "recent_messages" in streams:
        recent = fetch_recent_messages(access_token, config, user_id)
        if len(recent["userMessages"]) <= 1:
            warnings.append(
                "Slack found one or fewer authenticated-user messages in the bounded recent history window; latestMessage may not be the user's true latest Slack message."
            )
        raw_files.append(
            write_raw_json("slack", run_id, "recent-messages.json", {
                "coverage": recent["coverage"],
                "fetchedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                "userId": user_id,
                "conversations": recent["conversations"],
                "userMessages": recent["userMessages"],
            })
        )
        
    if my_messages_search or recent:
        latest_source = "search.messages" if my_messages_search is not None and my_messages_search.get("userMessages") else "conversations.history"
        latest_messages = my_messages_search.get("userMessages") if latest_source == "search.messages" and my_messages_search is not None else (recent.get("userMessages") if recent is not None else [])
        
        raw_files.append(
            write_raw_json("slack", run_id, "my-recent-messages.json", {
                "coverage": {
                    "definitiveForLatestMessage": latest_source == "search.messages",
                    "latestMessageSource": latest_source,
                    "recent": recent.get("coverage") if recent is not None else None,
                    "search": my_messages_search.get("coverage") if my_messages_search is not None else None,
                    "searchError": my_messages_search_error,
                },
                "definitiveForLatestMessage": latest_source == "search.messages",
                "fetchedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                "latestMessage": latest_messages[0] if latest_messages else None,
                "note": (
                    "latestMessage is computed from Slack search.messages sorted by timestamp descending for the authenticated user."
                    if latest_source == "search.messages"
                    else "latestMessage is only the latest authenticated-user message found in bounded conversations.history fallback data. It is not a reliable global answer for the user's true latest Slack message. Add the Slack user-token search:read scope and rerun openwiki auth slack to enable definitive self-message search."
                ),
                "recentUserMessages": recent["userMessages"] if recent else [],
                "searchUserMessages": my_messages_search["userMessages"] if my_messages_search else [],
                "source": latest_source,
                "user": user,
                "userId": user_id,
                "userMessages": latest_messages,
            })
        )
        
    if "assistant_search" in streams:
        searches = []
        for query in config.get("assistantSearchQueries", []):
            if not query.strip():
                continue
            try:
                res = slack_api(access_token, "assistant.search.context", {"query": query})
                searches.append({
                    "query": query,
                    "result": res
                })
            except Exception as e:
                warnings.append(f"Slack assistant search context failed for query '{query}': {str(e)}")
                
        if searches:
            raw_files.append(
                write_raw_json("slack", run_id, "assistant-search.json", {
                    "fetchedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                    "searches": searches,
                    "userId": user_id,
                })
            )
        else:
            warnings.append(
                "assistant_search requested but assistantSearchQueries is empty."
            )
            
    next_state = update_state_with_run(state, {
        "at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "rawFiles": raw_files,
        "runId": run_id,
        "status": "success" if raw_files else "skipped",
        "warnings": warnings,
    })
    write_connector_state("slack", next_state)
    
    return {
        "connectorId": "slack",
        "message": f"Fetched {len(raw_files)} Slack dump(s).",
        "rawFiles": raw_files,
        "runId": run_id,
        "statePath": "~/.openwiki/connectors/slack/state.json",
        "status": "success" if raw_files else "skipped",
        "warnings": warnings,
    }

def create_slack_connector() -> Dict[str, Any]:
    return {
        "backend": "direct-api",
        "description": "Fetches Slack conversations, recent messages, and assistant search context with a Slack user token.",
        "displayName": "Slack",
        "id": "slack",
        "requiredEnv": ["OPENWIKI_SLACK_USER_TOKEN"],
        "supportsAgenticDiscovery": False,
        "ingest": ingest,
    }
