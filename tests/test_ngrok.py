from pathlib import Path
from unittest import mock
import tempfile
import pytest

from openwiki_py.auth.ngrok import (
    validate_port,
    normalize_ngrok_url,
    get_redirect_uri_from_ngrok_tunnels,
    start_ngrok_tunnel,
)

def test_validate_port():
    assert validate_port(3000) == 3000
    with pytest.raises(ValueError):
        validate_port(80)
    with pytest.raises(ValueError):
        validate_port(70000)

def test_normalize_ngrok_url():
    res = normalize_ngrok_url("openwiki.ngrok.app")
    assert res["baseUrl"] == "https://openwiki.ngrok.app"
    assert res["redirectUri"] == "https://openwiki.ngrok.app/callback"
    
    with pytest.raises(ValueError):
        normalize_ngrok_url("http://openwiki.ngrok.app")  # Must be https
        
    with pytest.raises(ValueError):
        normalize_ngrok_url("openwiki.ngrok.app:8080")  # No port

def test_get_redirect_uri_from_ngrok_tunnels():
    mock_data = {
        "tunnels": [
            {
                "public_url": "https://random.ngrok-free.app",
                "config": {"addr": "http://localhost:53682"}
            }
        ]
    }
    uri = get_redirect_uri_from_ngrok_tunnels(mock_data, 53682)
    assert uri == "https://random.ngrok-free.app/callback"

@pytest.mark.asyncio
@mock.patch("subprocess.Popen")
async def test_start_ngrok_tunnel_custom_url(mock_popen):
    mock_proc = mock.MagicMock()
    mock_popen.return_value = mock_proc
    
    with tempfile.TemporaryDirectory() as tmpdir:
        home_path = Path(tmpdir)
        with mock.patch("openwiki_py.openwiki_home.openwiki_home_dir", home_path):
            with mock.patch("openwiki_py.env.openwiki_env_dir", home_path):
                with mock.patch("openwiki_py.env.openwiki_env_path", home_path / ".env"):
                    res = await start_ngrok_tunnel(port=3000, url="my-domain.ngrok-free.app")
            assert res["port"] == 3000
            assert res["baseUrl"] == "https://my-domain.ngrok-free.app"
            assert res["redirectUri"] == "https://my-domain.ngrok-free.app/callback"
            
            assert mock_popen.called
            args, kwargs = mock_popen.call_args
            assert "ngrok" in args[0]
            assert "http" in args[0]
            assert "3000" in args[0]
            assert "--url" in args[0]
            assert "https://my-domain.ngrok-free.app" in args[0]
