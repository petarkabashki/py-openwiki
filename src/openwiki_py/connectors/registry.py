from typing import List, Dict, TypedDict, Callable, Any, Optional, cast

class ConnectorRuntime(TypedDict, total=False):
    id: str
    displayName: str
    description: str
    requiredEnv: List[str]
    supportsAgenticDiscovery: Optional[bool]
    backend: Optional[str]
    ingest: Optional[Callable[..., Any]]

CONNECTOR_IDS = [
    "git-repo",
    "notion",
    "x",
    "google",
    "web-search",
    "hackernews",
    "slack",
]

def create_connector_registry() -> Dict[str, ConnectorRuntime]:
    from openwiki_py.constants import (
        OPENWIKI_NOTION_MCP_ACCESS_TOKEN_ENV_KEY,
    )
    from openwiki_py.connectors.sources.slack import create_slack_connector
    from openwiki_py.connectors.sources.git_repo import create_git_repo_connector
    from openwiki_py.connectors.sources.google import create_gmail_connector
    from openwiki_py.connectors.sources.hackernews import create_hackernews_connector

    from openwiki_py.connectors.sources.web_search import create_web_search_connector

    from openwiki_py.connectors.sources.mcp import create_mcp_connector
    from openwiki_py.connectors.sources.x import create_x_connector

    return {
        "git-repo": cast(ConnectorRuntime, create_git_repo_connector()),
        "google": cast(ConnectorRuntime, create_gmail_connector()),
        "hackernews": cast(ConnectorRuntime, create_hackernews_connector()),
        "notion": cast(ConnectorRuntime, create_mcp_connector({
            "description": "Notion connector backed by the hosted Notion MCP server or another configured read-only MCP server.",
            "displayName": "Notion",
            "id": "notion",
            "requiredEnv": [OPENWIKI_NOTION_MCP_ACCESS_TOKEN_ENV_KEY],
        })),
        "slack": cast(ConnectorRuntime, create_slack_connector()),
        "web-search": cast(ConnectorRuntime, create_web_search_connector()),
        "x": cast(ConnectorRuntime, create_x_connector()),
    }

def is_connector_id(value: str) -> bool:
    return value in CONNECTOR_IDS

def get_configured_connector_ids() -> List[str]:
    import os
    registry = create_connector_registry()
    configured = []
    for cid, connector in registry.items():
        req_env = connector.get("requiredEnv")
        if req_env is not None:
            if all(os.environ.get(env_key) for env_key in req_env):
                configured.append(cid)
    return configured
