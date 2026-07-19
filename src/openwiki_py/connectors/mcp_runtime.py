import re
import datetime
from urllib.parse import urlparse
from typing import Any, Dict, Optional, Tuple

from openwiki_py.diagnostics import is_secret_like_key
from openwiki_py.connectors.io import (
    create_run_id,
    read_connector_config,
    read_connector_state,
    update_state_with_run,
    write_connector_state,
    write_raw_json,
)
from openwiki_py.connectors.mcp_client import list_mcp_tools, execute_mcp_tool

MCP_CONNECTOR_IDS = {"notion"}

def is_mcp_connector_id(connector_id: str) -> bool:
    return connector_id in MCP_CONNECTOR_IDS

def sanitize_mcp_transport(transport: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not transport:
        return None
        
    sanitized = {
        "type": transport.get("type"),
    }
    if "args" in transport:
        sanitized["args"] = transport["args"]
    if "command" in transport:
        sanitized["command"] = transport["command"]
    if "env" in transport:
        sanitized["env"] = transport["env"]
    if "url" in transport:
        sanitized["url"] = transport["url"]
        
    headers = transport.get("headers")
    if headers:
        sanitized_headers = {}
        for k, v in headers.items():
            # Replace environment references like ${SECRET}
            sanitized_headers[k] = re.sub(r"\$\{?[A-Z_][A-Z0-9_]*\}?", "<env-ref>", v)
        sanitized["headers"] = sanitized_headers
        
    return sanitized

def sanitize_value(value: Any) -> Any:
    if isinstance(value, list):
        return [sanitize_value(v) for v in value]
    elif isinstance(value, dict):
        sanitized = {}
        for k, v in value.items():
            if is_secret_like_key(k):
                sanitized[k] = "<redacted>"
            else:
                sanitized[k] = sanitize_value(v)
        return sanitized
    return value

def is_hosted_notion_transport(transport: Optional[Dict[str, Any]]) -> bool:
    if not transport or transport.get("type") != "http":
        return False
    url_str = transport.get("url")
    if not url_str:
        return False
    try:
        url = urlparse(url_str)
        return (
            url.scheme == "https"
            and url.hostname == "mcp.notion.com"
            and url.path.rstrip("/") == "/mcp"
        )
    except Exception:
        return False

def looks_like_read_only_notion_tool(tool: Dict[str, Any]) -> bool:
    name = tool.get("name") or ""
    description = tool.get("description") or ""
    text = f"{name} {description}".lower()
    
    looks_read_only = any(
        x in text
        for x in ("search", "retrieve", "get", "list", "query", "read", "fetch", "find", "lookup", "load", "children")
    )
    looks_mutating = any(
        x in text
        for x in ("create", "update", "delete", "archive", "restore", "move", "patch", "insert", "append", "comment", "invite", "share", "upload", "write", "edit", "send", "add", "remove")
    )
    return looks_read_only and not looks_mutating

def get_tool_call_policy(connector_id: str, config: Dict[str, Any], tool: Dict[str, Any]) -> Tuple[bool, str]:
    allowed_tools = config.get("allowedTools") or []
    tool_name = tool.get("name") or ""
    
    if tool_name in allowed_tools:
        return True, "allowed by connector config allowedTools"
        
    annotations = tool.get("annotations") or {}
    if annotations.get("readOnlyHint") is True:
        return True, "allowed by MCP readOnlyHint annotation"
        
    if (
        connector_id == "notion"
        and is_hosted_notion_transport(config.get("transport"))
        and looks_like_read_only_notion_tool(tool)
    ):
        return True, "allowed by hosted Notion read-only tool name/description"
        
    return False, f"MCP tool {tool_name} is not marked read-only. Add it to allowedTools in the local connector config only if it is safe for ingestion."

def read_mcp_connector_config(connector_id: str) -> Dict[str, Any]:
    config = read_connector_config(connector_id, {
        "enabled": False,
        "readOnlyOperations": [],
    })
    if not config.get("enabled"):
        raise ValueError(f"{connector_id} MCP connector is not enabled.")
    if not config.get("transport"):
        raise ValueError(f"{connector_id} MCP connector config requires transport.")
    return config

def record_mcp_run(connector_id: str, state: Dict[str, Any], run: Dict[str, Any]) -> None:
    write_connector_state(
        connector_id,
        update_state_with_run(state, {
            "at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "rawFiles": run["rawFiles"],
            "runId": run["runId"],
            "status": run["status"],
            "warnings": run["warnings"],
        })
    )

def discover_mcp_connector_tools(connector_id: str) -> Dict[str, Any]:
    run_id = create_run_id()
    state = read_connector_state(connector_id)
    config = read_mcp_connector_config(connector_id)
    
    discovery = list_mcp_tools(config)
    tools = discovery.get("tools") or []
    
    raw_file = write_raw_json(connector_id, run_id, "mcp-tools.json", {
        "connectorId": connector_id,
        "generatedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "note": "Live MCP tools/list discovery. Tool names must be used exactly as returned.",
        "tools": tools,
        "transport": sanitize_mcp_transport(config.get("transport")),
    })
    
    record_mcp_run(connector_id, state, {
        "rawFiles": [raw_file],
        "runId": run_id,
        "status": "success",
        "warnings": [],
    })
    
    return {
        "connectorId": connector_id,
        "rawFile": raw_file,
        "runId": run_id,
        "tools": tools,
    }

def call_mcp_connector_tool(connector_id: str, tool_name: str, args: Dict[str, Any]) -> Dict[str, Any]:
    run_id = create_run_id()
    state = read_connector_state(connector_id)
    config = read_mcp_connector_config(connector_id)
    
    discovery = list_mcp_tools(config)
    tools = discovery.get("tools") or []
    
    tool = next((candidate for candidate in tools if candidate.get("name") == tool_name), None)
    if not tool:
        raise ValueError(
            f"MCP tool {tool_name} was not returned by tools/list for {connector_id}. Run openwiki_list_mcp_tools first and use an exact discovered name."
        )
        
    allowed, reason = get_tool_call_policy(connector_id, config, tool)
    if not allowed:
        raise PermissionError(reason)
        
    result = execute_mcp_tool(config, tool_name, args)
    raw_file = write_raw_json(
        connector_id,
        run_id,
        "mcp-tool-result.json",
        {
            "args": sanitize_value(args),
            "connectorId": connector_id,
            "generatedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "result": result,
            "tool": tool,
            "toolName": tool_name,
            "transport": sanitize_mcp_transport(config.get("transport")),
        }
    )
    
    record_mcp_run(connector_id, state, {
        "rawFiles": [raw_file],
        "runId": run_id,
        "status": "success",
        "warnings": [],
    })
    
    return {
        "allowedBy": reason,
        "connectorId": connector_id,
        "rawFile": raw_file,
        "result": result,
        "runId": run_id,
        "toolName": tool_name,
    }
