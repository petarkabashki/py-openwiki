import datetime
from typing import Any, Dict, List, Optional
from openwiki_py.connectors.io import (
    create_run_id,
    read_connector_config,
    read_connector_state,
    update_state_with_run,
    write_connector_state,
    write_raw_json,
)
from openwiki_py.connectors.mcp_client import list_mcp_tools, execute_mcp_read_only_operations
from openwiki_py.connectors.mcp_runtime import sanitize_mcp_transport

def finish_mcp_run(
    connector_id: str,
    message: str,
    raw_files: List[str],
    run_id: str,
    state: Dict[str, Any],
    status: str,
    warnings: List[str]
) -> Dict[str, Any]:
    next_state = update_state_with_run(state, {
        "at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "rawFiles": raw_files,
        "runId": run_id,
        "status": status,
        "warnings": warnings,
    })
    write_connector_state(connector_id, next_state)
    return {
        "connectorId": connector_id,
        "message": message,
        "rawFiles": raw_files,
        "runId": run_id,
        "statePath": f"~/.openwiki/connectors/{connector_id}/state.json",
        "status": status,
        "warnings": warnings,
    }

def ingest_mcp_connector(connector_id: str, definition: Dict[str, Any], options: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    if options is None:
        options = {}
        
    run_id = create_run_id()
    state = read_connector_state(connector_id)
    config = read_connector_config(connector_id, {
        "enabled": False,
        "readOnlyOperations": [],
    })
    
    # Merge options config if provided
    config.update(options.get("connectorConfig", {}))
    warnings: List[str] = []
    
    if not config.get("enabled"):
        return {
            "connectorId": connector_id,
            "message": f"{definition.get('displayName')} is not enabled. Configure ~/.openwiki/connectors/{connector_id}/config.json with an MCP transport.",
            "rawFiles": [],
            "runId": run_id,
            "statePath": f"~/.openwiki/connectors/{connector_id}/state.json",
            "status": "skipped",
            "warnings": warnings,
        }
        
    transport = config.get("transport")
    read_only_ops = config.get("readOnlyOperations")
    
    if not transport or not isinstance(read_only_ops, list):
        return finish_mcp_run(
            connector_id=connector_id,
            message="MCP config must include transport and readOnlyOperations.",
            raw_files=[],
            run_id=run_id,
            state=state,
            status="error",
            warnings=["MCP config must include transport and readOnlyOperations."]
        )
        
    if len(read_only_ops) == 0:
        try:
            discovery = list_mcp_tools(config)
            tools = discovery.get("tools") or []
            
            raw_file = write_raw_json(connector_id, run_id, "mcp-tools.json", {
                "connectorId": connector_id,
                "generatedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                "note": "No readOnlyOperations are configured. Use these discovered tools to choose read-only operations.",
                "tools": tools,
                "transport": sanitize_mcp_transport(config.get("transport")),
            })
            
            return finish_mcp_run(
                connector_id=connector_id,
                message=f"Discovered {len(tools)} MCP tool(s). Use openwiki_call_mcp_tool for interactive ingestion or save readOnlyOperations as an optional automation recipe.",
                raw_files=[raw_file],
                run_id=run_id,
                state=state,
                status="skipped",
                warnings=["No readOnlyOperations configured; listed available MCP tools instead of guessing."]
            )
        except Exception as e:
            return finish_mcp_run(
                connector_id=connector_id,
                message=f"Failed to discover MCP tools: {str(e)}",
                raw_files=[],
                run_id=run_id,
                state=state,
                status="error",
                warnings=[f"Failed to discover MCP tools: {str(e)}"]
            )
            
    try:
        execution = execute_mcp_read_only_operations(config)
        ops_result = execution.get("operations") or []
        
        raw_file = write_raw_json(connector_id, run_id, "mcp-results.json", {
            "connectorId": connector_id,
            "generatedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "mode": config.get("mode", "mcp-stdio"),
            "operations": ops_result,
            "readOnlyOperations": [
                {
                    "args": op.get("args"),
                    "name": op.get("name"),
                    "type": op.get("type"),
                }
                for op in read_only_ops
            ],
            "transport": sanitize_mcp_transport(config.get("transport")),
        })
        
        return finish_mcp_run(
            connector_id=connector_id,
            message=f"Executed {len(ops_result)} read-only MCP operation(s).",
            raw_files=[raw_file],
            run_id=run_id,
            state=state,
            status="success",
            warnings=warnings
        )
    except Exception as e:
        return finish_mcp_run(
            connector_id=connector_id,
            message=f"Failed to execute read-only MCP operations: {str(e)}",
            raw_files=[],
            run_id=run_id,
            state=state,
            status="error",
            warnings=[f"Failed to execute read-only MCP operations: {str(e)}"]
        )

def create_mcp_connector(input_def: Dict[str, Any]) -> Dict[str, Any]:
    definition = {
        **input_def,
        "backend": "mcp-stdio",
        "supportsAgenticDiscovery": True,
    }
    
    return {
        **definition,
        "ingest": lambda options=None: ingest_mcp_connector(input_def["id"], definition, options)
    }
