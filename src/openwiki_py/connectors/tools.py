import os
import json
from typing import Any, Dict, List, Optional
from functools import cmp_to_key
from pathlib import Path
from langchain_core.tools import StructuredTool
from openwiki_py.openwiki_home import (
    openwiki_home_dir,
    openwiki_local_wiki_dir,
    get_connector_config_path,
    get_connector_raw_dir,
    resolve_connector_raw_path,
)
from openwiki_py.connectors.registry import create_connector_registry

def list_files(root_dir: Path, current_dir: Path) -> List[str]:
    """Recursively lists files under current_dir relative to root_dir."""
    files: List[str] = []
    if not current_dir.exists():
        return []
    for entry in os.scandir(current_dir):
        if entry.is_dir():
            files.extend(list_files(root_dir, Path(entry.path)))
        elif entry.is_file():
            files.append(os.path.relpath(entry.path, root_dir))
    return files

def compare_raw_file_paths(left: str, right: str) -> int:
    left_parts = left.split("/", 1)
    right_parts = right.split("/", 1)
    left_run = left_parts[0] if len(left_parts) > 0 else ""
    left_file = left_parts[1] if len(left_parts) > 1 else ""
    right_run = right_parts[0] if len(right_parts) > 0 else ""
    right_file = right_parts[1] if len(right_parts) > 1 else ""
    
    if left_run != right_run:
        return 1 if left_run < right_run else -1
    if left_file != right_file:
        return -1 if left_file < right_file else 1
    return 0

def get_latest_run_id(files: List[str]) -> Optional[str]:
    if not files:
        return None
    return files[0].split("/", 1)[0]

def list_connectors() -> str:
    """Lists built-in OpenWiki connectors, their backends, required env status, and configuration details."""
    registry = create_connector_registry()
    connectors = []
    
    for cid, conn in registry.items():
        config_path = get_connector_config_path(cid)
        config_exists = config_path.exists()
        
        req_env = conn.get("requiredEnv", [])
        required_env_status = [{"key": k, "set": bool(os.environ.get(k))} for k in req_env]
        all_required_env_set = all(env["set"] for env in required_env_status)
        
        connectors.append({
            "authConfigured": len(req_env) == 0 or all_required_env_set,
            "backend": conn.get("backend", "unknown"),
            "configExists": config_exists,
            "configPath": str(config_path),
            "description": conn.get("description", ""),
            "displayName": conn.get("displayName", ""),
            "id": cid,
            "rawDir": str(get_connector_raw_dir(cid)),
            "readyForIngestion": config_exists and all_required_env_set,
            "requiredEnv": req_env,
            "requiredEnvStatus": required_env_status,
            "supportsAgenticDiscovery": conn.get("supportsAgenticDiscovery", False),
        })
        
    result = {
        "note": "Secret values are never returned. requiredEnvStatus reports presence only.",
        "homeDir": str(openwiki_home_dir),
        "wikiDir": str(openwiki_local_wiki_dir),
        "connectors": connectors,
    }
    return json.dumps(result, indent=2)

def list_mcp_tools(connectorId: str) -> str:
    """Lists live MCP tools for a configured MCP connector. Input: connectorId (e.g. notion)."""
    from openwiki_py.connectors.mcp_runtime import discover_mcp_connector_tools
    try:
        res = discover_mcp_connector_tools(connectorId)
        return json.dumps(res, indent=2)
    except Exception as e:
        return json.dumps({"error": str(e)}, indent=2)

def call_mcp_tool(connectorId: str, toolName: str, args: Dict[str, Any]) -> str:
    """Calls a dynamic dynamic read-only MCP tool."""
    from openwiki_py.connectors.mcp_runtime import call_mcp_connector_tool
    try:
        res = call_mcp_connector_tool(connectorId, toolName, args)
        return json.dumps(res, indent=2)
    except Exception as e:
        return json.dumps({"error": str(e)}, indent=2)

def ingest_connector(connectorId: str, limit: Optional[int] = None, streams: Optional[List[str]] = None, windowHours: Optional[int] = None) -> str:
    """Runs ingestion for a single connector ID. Options limit, streams, windowHours are optional."""
    registry = create_connector_registry()
    if connectorId not in registry:
        return json.dumps({"error": f"Connector {connectorId} not found in registry."}, indent=2)
        
    conn = registry[connectorId]
    ingest_func = conn.get("ingest")
    if not ingest_func:
        return json.dumps({"error": f"Connector {connectorId} does not support ingestion."}, indent=2)
        
    options: Dict[str, Any] = {}
    if limit is not None:
        options["limit"] = limit
    if streams is not None:
        options["streams"] = streams
    if windowHours is not None:
        options["windowHours"] = windowHours
        
    try:
        res = ingest_func(options)
        return json.dumps(res, indent=2)
    except Exception as e:
        return json.dumps({"error": f"Ingestion failed: {str(e)}"}, indent=2)

def ingest_all_connectors() -> str:
    """Ingests all configured connectors."""
    registry = create_connector_registry()
    results = []
    
    for cid, conn in registry.items():
        ingest_func = conn.get("ingest")
        if ingest_func:
            try:
                results.append(ingest_func())
            except Exception as e:
                results.append({"connectorId": cid, "status": "failed", "error": str(e)})
                
    return json.dumps({"results": results}, indent=2)

def list_raw_items(connectorId: str) -> str:
    """Lists raw files for a connector under ~/.openwiki/connectors/<id>/raw."""
    raw_dir = get_connector_raw_dir(connectorId)
    files = list_files(raw_dir, raw_dir)
    files.sort(key=cmp_to_key(compare_raw_file_paths))
    latest_run_id = get_latest_run_id(files)
    
    latest_files = []
    if latest_run_id is not None:
        latest_files = [f for f in files if f.startswith(f"{latest_run_id}/")]
        
    result = {
        "connectorId": connectorId,
        "files": files,
        "latestFiles": latest_files,
        "latestRunId": latest_run_id,
        "note": "Files are sorted newest run first so agents should prefer latestFiles for current answers.",
        "rawDir": str(raw_dir),
    }
    return json.dumps(result, indent=2)

def read_raw_item(connectorId: str, path: str, maxBytes: Optional[int] = 100_000) -> str:
    """Reads a raw connector file contents by connector ID and relative path."""
    try:
        file_path = resolve_connector_raw_path(connectorId, path)
        if not file_path.exists():
            return json.dumps({"error": f"File not found at {file_path}"}, indent=2)
            
        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read()
            
        limit = max(1, min(maxBytes or 100_000, 500_000))
        truncated = len(content) > limit
        
        result = {
            "connectorId": connectorId,
            "content": content[:limit],
            "filePath": str(file_path),
            "truncated": truncated,
        }
        return json.dumps(result, indent=2)
    except Exception as e:
        return json.dumps({"error": str(e)}, indent=2)

def create_openwiki_connector_tools() -> List[StructuredTool]:
    """Exposes all connector runtime tools to the LLM agent."""
    return [
        StructuredTool.from_function(
            func=list_connectors,
            name="openwiki_list_connectors",
            description="List built-in OpenWiki connectors, their backends, required env status, config paths, and raw directories."
        ),
        StructuredTool.from_function(
            func=list_mcp_tools,
            name="openwiki_list_mcp_tools",
            description="List live MCP tools for a configured MCP connector."
        ),
        StructuredTool.from_function(
            func=call_mcp_tool,
            name="openwiki_call_mcp_tool",
            description="Call one exact discovered read-only MCP tool."
        ),
        StructuredTool.from_function(
            func=ingest_connector,
            name="openwiki_ingest_connector",
            description="Run deterministic ingestion for one built-in connector and write raw data under raw directory."
        ),
        StructuredTool.from_function(
            func=ingest_all_connectors,
            name="openwiki_ingest_all_connectors",
            description="Run deterministic ingestion for all configured built-in connectors."
        ),
        StructuredTool.from_function(
            func=list_raw_items,
            name="openwiki_list_raw_items",
            description="List raw files for a connector under ~/.openwiki/connectors/<id>/raw."
        ),
        StructuredTool.from_function(
            func=read_raw_item,
            name="openwiki_read_raw_item",
            description="Read a raw connector file contents by connector ID and relative path."
        ),
    ]
