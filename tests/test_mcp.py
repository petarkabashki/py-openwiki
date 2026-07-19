import json
import os
from pathlib import Path
from unittest import mock
import pytest
import tempfile
import time

from openwiki_py.connectors.mcp_client import (
    validate_command,
    validate_command_arg,
    validate_mcp_url,
    resolve_template_env_references,
    StdioJsonRpcClient,
    HttpJsonRpcClient,
)
from openwiki_py.connectors.mcp_runtime import (
    looks_like_read_only_notion_tool,
    get_tool_call_policy,
    discover_mcp_connector_tools,
    call_mcp_connector_tool,
)
from openwiki_py.connectors.sources.mcp import ingest_mcp_connector
from openwiki_py.openwiki_home import (
    get_connector_config_path,
    get_connector_raw_dir,
)

def test_validation_helpers():
    # command validation
    validate_command("node")
    validate_command("python3")
    with pytest.raises(ValueError):
        validate_command("rm -rf /") # contains space
        
    # command arg validation
    validate_command_arg("arg1")
    with pytest.raises(ValueError):
        validate_command_arg("arg\n1") # contains newline
        
    # url validation
    validate_mcp_url("https://mcp.notion.com/mcp")
    validate_mcp_url("http://localhost:8000/mcp")
    validate_mcp_url("http://127.0.0.1:8000/mcp")
    with pytest.raises(ValueError):
        validate_mcp_url("http://not-localhost.com/mcp") # http non-localhost

def test_resolve_template_env_references():
    with mock.patch.dict(os.environ, {"MOCK_KEY": "secret_val"}):
        res = resolve_template_env_references("Bearer ${MOCK_KEY}", "Authorization")
        assert res == "Bearer secret_val"
        
    # literal checks
    with pytest.raises(ValueError):
        resolve_template_env_references("literal_secret", "Authorization")

def test_stdio_jsonrpc_client():
    # Mock subprocess.Popen
    mock_proc = mock.MagicMock()
    mock_proc.stdin = mock.MagicMock()
    mock_proc.stdout = mock.MagicMock()
    
    # We mock readline to return a response message when we write request
    def mock_readline():
        # wait a bit then return mock response
        time.sleep(0.05)
        return json.dumps({
            "jsonrpc": "2.0",
            "id": 1,
            "result": {"status": "ok"}
        }) + "\n"
        
    mock_proc.stdout.readline.side_effect = mock_readline
    
    with mock.patch("subprocess.Popen", return_value=mock_proc):
        client = StdioJsonRpcClient("node", [], {})
        try:
            res = client.request("initialize", {"capabilities": {}})
            assert res == {"status": "ok"}
        finally:
            client.close()

def test_http_jsonrpc_client_sse():
    mock_res = mock.MagicMock()
    mock_res.ok = True
    mock_res.status_code = 200
    mock_res.headers = {
        "content-type": "text/event-stream",
        "mcp-session-id": "session-123"
    }
    mock_res.text = "data: {\"jsonrpc\": \"2.0\", \"id\": 1, \"result\": {\"status\": \"initialized\"}}\n\n"
    
    with mock.patch("requests.post", return_value=mock_res) as mock_post:
        client = HttpJsonRpcClient("https://mcp.notion.com/mcp", {"Authorization": "Bearer secret"})
        client.initialize()
        assert mock_post.called
        assert client.session_id == "session-123"

def test_read_only_notion_tool_looks():
    assert looks_like_read_only_notion_tool({"name": "search_pages", "description": "Search Notion pages"})
    assert looks_like_read_only_notion_tool({"name": "list_children", "description": "Retrieve children blocks"})
    # mutating
    assert not looks_like_read_only_notion_tool({"name": "create_page", "description": "Create Notion page"})
    assert not looks_like_read_only_notion_tool({"name": "delete_block", "description": "Delete block"})

def test_tool_call_policy():
    config = {
        "transport": {
            "type": "http",
            "url": "https://mcp.notion.com/mcp"
        },
        "allowedTools": ["force_allowed_tool"]
    }
    
    # 1. allowedTools match
    allowed, _ = get_tool_call_policy("notion", config, {"name": "force_allowed_tool"})
    assert allowed
    
    # 2. readOnlyHint annotation
    allowed, _ = get_tool_call_policy("notion", config, {"name": "any_tool", "annotations": {"readOnlyHint": True}})
    assert allowed
    
    # 3. Notion hosted read-only matching
    allowed, _ = get_tool_call_policy("notion", config, {"name": "search_pages", "description": "Search pages"})
    assert allowed
    
    # 4. Mutating rejected
    allowed, _ = get_tool_call_policy("notion", config, {"name": "update_page"})
    assert not allowed

@mock.patch("openwiki_py.connectors.mcp_runtime.list_mcp_tools")
def test_discover_mcp_connector_tools(mock_list):
    mock_list.return_value = {
        "tools": [
            {"name": "search_pages", "description": "Search"}
        ]
    }
    
    with tempfile.TemporaryDirectory() as tmpdir:
        home_path = Path(tmpdir)
        with mock.patch("openwiki_py.openwiki_home.openwiki_home_dir", home_path):
            config_path = get_connector_config_path("notion")
            config_path.parent.mkdir(parents=True, exist_ok=True)
            with open(config_path, "w") as f:
                json.dump({
                    "enabled": True,
                    "transport": {
                        "type": "http",
                        "url": "https://mcp.notion.com/mcp"
                    }
                }, f)
                
            res = discover_mcp_connector_tools("notion")
            assert res["connectorId"] == "notion"
            assert len(res["tools"]) == 1
            assert res["tools"][0]["name"] == "search_pages"
            
            raw_dir = get_connector_raw_dir("notion")
            assert (raw_dir / res["rawFile"]).exists()

@mock.patch("openwiki_py.connectors.mcp_runtime.execute_mcp_tool")
@mock.patch("openwiki_py.connectors.mcp_runtime.list_mcp_tools")
def test_call_mcp_connector_tool(mock_list, mock_execute):
    mock_list.return_value = {
        "tools": [
            {"name": "search_pages", "description": "Search pages"}
        ]
    }
    mock_execute.return_value = {"results": "some-pages"}
    
    with tempfile.TemporaryDirectory() as tmpdir:
        home_path = Path(tmpdir)
        with mock.patch("openwiki_py.openwiki_home.openwiki_home_dir", home_path):
            config_path = get_connector_config_path("notion")
            config_path.parent.mkdir(parents=True, exist_ok=True)
            with open(config_path, "w") as f:
                json.dump({
                    "enabled": True,
                    "transport": {
                        "type": "http",
                        "url": "https://mcp.notion.com/mcp"
                    }
                }, f)
                
            res = call_mcp_connector_tool("notion", "search_pages", {"query": "test"})
            assert res["toolName"] == "search_pages"
            assert res["result"] == {"results": "some-pages"}

@mock.patch("openwiki_py.connectors.sources.mcp.list_mcp_tools")
def test_ingest_mcp_connector_discovery(mock_list):
    mock_list.return_value = {
        "tools": [{"name": "search_pages"}]
    }
    with tempfile.TemporaryDirectory() as tmpdir:
        home_path = Path(tmpdir)
        with mock.patch("openwiki_py.openwiki_home.openwiki_home_dir", home_path):
            config_path = get_connector_config_path("notion")
            config_path.parent.mkdir(parents=True, exist_ok=True)
            with open(config_path, "w") as f:
                json.dump({
                    "enabled": True,
                    "transport": {
                        "type": "http",
                        "url": "https://mcp.notion.com/mcp"
                    },
                    "readOnlyOperations": []
                }, f)
                
            res = ingest_mcp_connector("notion", {"displayName": "Notion"})
            assert res["status"] == "skipped"
            assert "Discovered 1 MCP tool" in res["message"]

@mock.patch("openwiki_py.connectors.sources.mcp.execute_mcp_read_only_operations")
def test_ingest_mcp_connector_execution(mock_execute):
    mock_execute.return_value = {
        "operations": [
            {"name": "search_pages", "result": {"data": 123}, "type": "tool"}
        ]
    }
    with tempfile.TemporaryDirectory() as tmpdir:
        home_path = Path(tmpdir)
        with mock.patch("openwiki_py.openwiki_home.openwiki_home_dir", home_path):
            config_path = get_connector_config_path("notion")
            config_path.parent.mkdir(parents=True, exist_ok=True)
            with open(config_path, "w") as f:
                json.dump({
                    "enabled": True,
                    "transport": {
                        "type": "http",
                        "url": "https://mcp.notion.com/mcp"
                    },
                    "readOnlyOperations": [
                        {"name": "search_pages", "type": "tool", "args": {}}
                    ]
                }, f)
                
            res = ingest_mcp_connector("notion", {"displayName": "Notion"})
            assert res["status"] == "success"
            assert "Executed 1 read-only MCP operation" in res["message"]
