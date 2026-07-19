import os
from unittest import mock
from openwiki_py.connectors.registry import (
    create_connector_registry,
    get_configured_connector_ids,
)

def test_connector_registry_contains_expected_connectors():
    registry = create_connector_registry()
    assert "git-repo" in registry
    assert "google" in registry
    assert "notion" in registry
    assert "slack" in registry
    assert "web-search" in registry

def test_get_configured_connector_ids():
    # Mock configured env vars
    with mock.patch.dict(os.environ, {
        "OPENWIKI_SLACK_USER_TOKEN": "xoxp-mock",
        "TAVILY_API_KEY": "tvly-mock",
    }):
        configured = get_configured_connector_ids()
        assert "slack" in configured
        assert "web-search" in configured
        assert "notion" not in configured

def test_create_openwiki_connector_tools():
    from openwiki_py.connectors.tools import create_openwiki_connector_tools
    tools = create_openwiki_connector_tools()
    assert len(tools) == 7
    tool_names = [t.name for t in tools]
    assert "openwiki_list_connectors" in tool_names
    assert "openwiki_ingest_connector" in tool_names
    assert "openwiki_list_raw_items" in tool_names
    assert "openwiki_read_raw_item" in tool_names

