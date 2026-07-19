import json
from pathlib import Path
from unittest import mock
import tempfile
import pytest

from openwiki_py.auth.configure import (
    get_connector_id_for_provider,
    should_discover_tools_after_auth,
    configure_auth_provider,
    list_auth_provider_tools,
)

def test_helpers():
    assert get_connector_id_for_provider("gmail") == "google"
    assert get_connector_id_for_provider("slack") == "slack"
    assert get_connector_id_for_provider("notion") == "notion"
    
    assert should_discover_tools_after_auth("notion") is True
    assert should_discover_tools_after_auth("slack") is False
    assert should_discover_tools_after_auth("gmail") is False

def test_configure_auth_provider():
    with tempfile.TemporaryDirectory() as tmpdir:
        home_path = Path(tmpdir)
        config_path = home_path / "connectors" / "notion" / "config.json"
        
        def mock_get_path(connector_id):
            return home_path / "connectors" / connector_id / "config.json"
            
        def mock_ensure_home(connector_id):
            (home_path / "connectors" / connector_id).mkdir(parents=True, exist_ok=True)
            
        with mock.patch("openwiki_py.auth.configure.get_connector_config_path", side_effect=mock_get_path):
            with mock.patch("openwiki_py.auth.configure.ensure_connector_home", side_effect=mock_ensure_home):
                # Test Notion configuration creation
                res = configure_auth_provider("notion")
                assert res["status"] == "created"
                assert res["provider"] == "notion"
                assert config_path.exists()
                
                with open(config_path, "r") as f:
                    data = json.load(f)
                assert data["enabled"] is True
                assert data["transport"]["type"] == "http"
                assert "OPENWIKI_NOTION_MCP_ACCESS_TOKEN" in data["transport"]["headers"]["Authorization"]
                
                # Preserving config without force
                res_exists = configure_auth_provider("notion")
                assert res_exists["status"] == "exists"
                
                # Modifying and forcing update
                with open(config_path, "w") as f:
                    json.dump({"custom": "data"}, f)
                    
                res_force = configure_auth_provider("notion", {"force": True})
                assert res_force["status"] == "updated"
                with open(config_path, "r") as f:
                    data2 = json.load(f)
                assert "transport" in data2

@mock.patch("openwiki_py.auth.configure.discover_mcp_connector_tools")
def test_list_auth_provider_tools(mock_discover):
    mock_discover.return_value = {
        "rawFile": "mcp-tools.json",
        "tools": [{"name": "search_pages"}]
    }
    
    with tempfile.TemporaryDirectory() as tmpdir:
        home_path = Path(tmpdir)
        
        def mock_get_path(connector_id):
            return home_path / "connectors" / connector_id / "config.json"
            
        def mock_ensure_home(connector_id):
            (home_path / "connectors" / connector_id).mkdir(parents=True, exist_ok=True)
            
        with mock.patch("openwiki_py.auth.configure.get_connector_config_path", side_effect=mock_get_path):
            with mock.patch("openwiki_py.auth.configure.ensure_connector_home", side_effect=mock_ensure_home):
                # Error when config doesn't exist
                with pytest.raises(RuntimeError):
                    list_auth_provider_tools("notion")
                    
                # Create config
                configure_auth_provider("notion")
                
                # Error if provider is not an MCP provider
                configure_auth_provider("slack")
                with pytest.raises(ValueError):
                    list_auth_provider_tools("slack")
                    
                # Successful listing
                res = list_auth_provider_tools("notion")
                assert res["provider"] == "notion"
                assert res["rawFile"] == "mcp-tools.json"
                assert len(res["tools"]) == 1
                assert res["tools"][0]["name"] == "search_pages"
