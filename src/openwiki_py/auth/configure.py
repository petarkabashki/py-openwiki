import os
import json
from typing import Any, Dict, List, Optional
from openwiki_py.openwiki_home import (
    ensure_connector_home,
    get_connector_config_path,
)
from openwiki_py.connectors.mcp_runtime import (
    discover_mcp_connector_tools,
    is_mcp_connector_id,
)

OPENWIKI_NOTION_MCP_ACCESS_TOKEN_ENV_KEY = "OPENWIKI_NOTION_MCP_ACCESS_TOKEN"

def get_connector_id_for_provider(provider: str) -> str:
    return "google" if provider == "gmail" else provider

def should_discover_tools_after_auth(provider: str) -> bool:
    return is_mcp_connector_id(get_connector_id_for_provider(provider))

def get_default_config(provider: str) -> Dict[str, Any]:
    if provider == "notion":
        return {
            "enabled": True,
            "readOnlyOperations": [],
            "transport": {
                "headers": {
                    "Authorization": f"Bearer ${{{OPENWIKI_NOTION_MCP_ACCESS_TOKEN_ENV_KEY}}}"
                },
                "type": "http",
                "url": "https://mcp.notion.com/mcp",
            }
        }
    elif provider == "slack":
        return {
            "assistantSearchQueries": [],
            "conversationScanLimit": 500,
            "conversationTypes": ["public_channel", "private_channel", "im", "mpim"],
            "enabled": True,
            "maxConversations": 50,
            "messagesPerConversation": 50,
            "myMessagesSearchLimit": 20,
            "streams": ["my_messages_search", "recent_messages"],
        }
    elif provider == "gmail":
        return {
            "enabled": True,
            "format": "full",
            "includeSpamTrash": False,
            "labelIds": [],
            "maxMessages": 100,
            "metadataHeaders": [
                "From",
                "To",
                "Cc",
                "Bcc",
                "Subject",
                "Date",
                "Message-ID",
            ],
            "note": "Direct Gmail API ingestion. Tokens stay in ~/.openwiki/.env. query defaults to the last day of mail.",
            "pageSize": 100,
            "provider": "gmail",
            "query": "newer_than:1d",
        }
    # x/twitter
    return {
        "enabled": True,
        "listIds": [],
        "maxPagesPerStream": 2,
        "streams": [
            "home_timeline",
            "user_posts",
            "mentions",
            "bookmarks",
            "list_posts",
        ],
    }

def get_next_steps(provider: str, wrote_config: bool) -> List[str]:
    prefix = (
        "Review the generated connector config."
        if wrote_config
        else "Existing connector config was preserved; pass --force to overwrite it."
    )
    if provider == "notion":
        return [
            prefix,
            "Run openwiki personal --update and the agent can discover and call read-only Notion MCP tools automatically.",
            "Use openwiki auth tools notion only when you want to inspect the live MCP tool list yourself.",
        ]
    elif provider == "slack":
        return [
            prefix,
            "Slack direct API ingestion is enabled by default for self-message search and recent messages.",
            "Add assistantSearchQueries and the assistant_search stream when you want Slack assistant search ingestion.",
        ]
    elif provider == "gmail":
        return [
            prefix,
            "Gmail direct API ingestion is enabled by default for the last day of mail.",
            "Adjust query/maxMessages/format if you want a different ingestion window or payload size.",
        ]
    return [
        prefix,
        "Edit listIds if you want X list ingestion.",
        "Run openwiki personal --update after auth and config are complete.",
    ]

def configure_auth_provider(provider: str, options: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    if options is None:
        options = {}
    connector_id = get_connector_id_for_provider(provider)
    ensure_connector_home(connector_id)
    config_path = get_connector_config_path(connector_id)
    
    existing = None
    if config_path.exists():
        try:
            with open(config_path, "r", encoding="utf8") as f:
                existing = f.read()
        except Exception:
            pass
            
    if existing is not None and not options.get("force"):
        return {
            "configPath": str(config_path),
            "nextSteps": get_next_steps(provider, False),
            "provider": provider,
            "status": "exists",
        }
        
    config_data = get_default_config(provider)
    with open(config_path, "w", encoding="utf8") as f:
        json.dump(config_data, f, indent=2)
        f.write("\n")
        
    try:
        os.chmod(config_path, 0o600)
    except Exception:
        pass
        
    return {
        "configPath": str(config_path),
        "nextSteps": get_next_steps(provider, True),
        "provider": provider,
        "status": "created" if existing is None else "updated",
    }

def list_auth_provider_tools(provider: str) -> Dict[str, Any]:
    connector_id = get_connector_id_for_provider(provider)
    ensure_connector_home(connector_id)
    config_path = get_connector_config_path(connector_id)
    
    if not config_path.exists():
        raise RuntimeError(f"Connector config does not exist. Run openwiki auth {provider} first.")
        
    if not is_mcp_connector_id(connector_id):
        raise ValueError(f"{provider} does not expose MCP tools.")
        
    result = discover_mcp_connector_tools(connector_id)
    return {
        "configPath": str(config_path),
        "provider": provider,
        "rawFile": result["rawFile"],
        "tools": result["tools"],
    }
