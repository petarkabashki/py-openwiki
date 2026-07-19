import urllib.request
import urllib.parse
import pytest
import threading
import time
from unittest import mock
from openwiki_py.auth.oauth import run_oauth_callback_server, get_oauth_authorization_url

def test_get_oauth_authorization_url():
    url = get_oauth_authorization_url("slack", "http://127.0.0.1:3000/callback", "state-123")
    assert "slack.com/oauth/v2/authorize" in url
    assert "state-123" in url
    assert "redirect_uri=" in url

def test_oauth_callback_server_success():
    # Spin up the callback server on a non-standard port to avoid conflicts
    port = 3005
    results = {}

    def run_server():
        try:
            res = run_oauth_callback_server(port)
            results["code"] = res
        except Exception as e:
            results["error"] = str(e)

    t = threading.Thread(target=run_server)
    t.start()
    
    # Wait for server to start
    time.sleep(1.0)
    
    # Hit the local callback URL with a HTTP GET request
    url = f"http://127.0.0.1:{port}/callback?code=mock-code&state=mock-state"
    try:
        req = urllib.request.urlopen(url)
        content = req.read()
        assert req.status == 200
        assert b"authorization complete" in content
    except Exception as e:
        pytest.fail(f"HTTP request failed: {e}")

    t.join(timeout=5)
    
    assert results.get("code") == "mock-state:mock-code"

@mock.patch("requests.post")
@mock.patch("requests.get")
def test_register_mcp_oauth_client(mock_get, mock_post):
    # Mock protected resource metadata response
    mock_res_protected = mock.MagicMock()
    mock_res_protected.ok = True
    mock_res_protected.json.return_value = {
        "authorization_servers": ["https://issuer.com"]
    }
    
    # Mock auth server metadata response
    mock_res_auth = mock.MagicMock()
    mock_res_auth.ok = True
    mock_res_auth.json.return_value = {
        "authorization_endpoint": "https://issuer.com/oauth/auth",
        "token_endpoint": "https://issuer.com/oauth/token",
        "registration_endpoint": "https://issuer.com/oauth/register"
    }
    
    mock_get.side_effect = [mock_res_protected, mock_res_auth]
    
    # Mock dynamic client registration response
    mock_res_reg = mock.MagicMock()
    mock_res_reg.ok = True
    mock_res_reg.json.return_value = {
        "client_id": "dynamic-client-id-xyz"
    }
    mock_post.return_value = mock_res_reg
    
    from openwiki_py.auth.providers import get_auth_provider
    from openwiki_py.auth.oauth import register_mcp_oauth_client
    
    provider = get_auth_provider("notion")
    res = register_mcp_oauth_client(provider, "http://127.0.0.1:3000/callback")
    
    assert res["authUrl"] == "https://issuer.com/oauth/auth"
    assert res["clientId"] == "dynamic-client-id-xyz"
    assert res["tokenUrl"] == "https://issuer.com/oauth/token"
    assert res["clientAuth"] == "none"
    
    assert mock_post.called
    args, kwargs = mock_post.call_args
    assert kwargs["json"]["client_name"] == "OpenWiki"
    assert kwargs["json"]["redirect_uris"] == ["http://127.0.0.1:3000/callback"]
