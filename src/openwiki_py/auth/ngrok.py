import sys
import time
import subprocess
import urllib.parse
import re
import requests
from typing import Any, Dict, Optional
from openwiki_py.env import save_openwiki_env

DEFAULT_CALLBACK_PORT = 53682
OAUTH_CALLBACK_PORT_ENV_KEY = "OPENWIKI_OAUTH_CALLBACK_PORT"
HTTPS_OAUTH_REDIRECT_URI_ENV_KEY = "OPENWIKI_HTTPS_OAUTH_REDIRECT_URI"
NGROK_API_URL = "http://127.0.0.1:4040/api/tunnels"
NGROK_DISCOVERY_TIMEOUT_S = 15.0
NGROK_DISCOVERY_POLL_S = 0.5

def validate_port(port: int) -> int:
    try:
        val = int(port)
        if val < 1024 or val > 65535:
            raise ValueError()
        return val
    except ValueError:
        raise ValueError("ngrok local port must be between 1024 and 65535.")

def normalize_ngrok_url(value: str) -> Dict[str, str]:
    with_scheme = value if re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:", value) else f"https://{value}"
    url = urllib.parse.urlparse(with_scheme)
    
    if url.scheme != "https":
        raise ValueError("ngrok custom URL must use https.")
        
    if url.username or url.password or url.query or url.fragment:
        raise ValueError("ngrok custom URL must not include credentials, query, or fragment.")
        
    if ":" in url.netloc and not url.netloc.startswith("["): # check if port exists in netloc
        # check if it has a port
        parts = url.netloc.split(":")
        if len(parts) > 1 and parts[-1].isdigit():
            raise ValueError("ngrok custom URL must not include a port.")
            
    if url.path not in ("", "/", "/callback"):
        raise ValueError("ngrok custom URL path must be empty or /callback.")
        
    # hostname validation
    hostname = url.hostname or ""
    if len(hostname) > 253 or not re.match(r"^(?=.{1,253}$)([A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,63}$", hostname):
        raise ValueError("ngrok custom URL must include a valid DNS hostname.")
        
    base_url = f"https://{hostname}"
    return {
        "baseUrl": base_url,
        "redirectUri": f"{base_url}/callback",
    }

def get_redirect_uri_from_ngrok_tunnels(tunnels_data: Any, port: int) -> Optional[str]:
    if not isinstance(tunnels_data, dict) or "tunnels" not in tunnels_data:
        return None
        
    tunnels = tunnels_data["tunnels"]
    if not isinstance(tunnels, list):
        return None
        
    https_tunnels = []
    for t in tunnels:
        if not isinstance(t, dict):
            continue
        public_url = t.get("public_url")
        if not isinstance(public_url, str) or not public_url.startswith("https://"):
            continue
            
        config = t.get("config") or {}
        addr = config.get("addr") or ""
        
        matches_port = False
        if str(addr) == str(port) or str(addr).endswith(f":{port}"):
            matches_port = True
        else:
            try:
                parsed = urllib.parse.urlparse(str(addr))
                if parsed.port == port:
                    matches_port = True
            except Exception:
                pass
                
        https_tunnels.append({
            "baseUrl": public_url.rstrip("/"),
            "matchesPort": matches_port
        })
        
    matching = [t for t in https_tunnels if t["matchesPort"]]
    if matching:
        return f"{matching[0]['baseUrl']}/callback"
    elif len(https_tunnels) == 1:
        return f"{https_tunnels[0]['baseUrl']}/callback"
    return None

async def fetch_ngrok_redirect_uri(port: int) -> Optional[str]:
    try:
        res = requests.get(NGROK_API_URL, timeout=2.0)
        if res.ok:
            return get_redirect_uri_from_ngrok_tunnels(res.json(), port)
    except Exception:
        pass
    return None

async def wait_for_random_ngrok_redirect_uri(port: int) -> Optional[str]:
    started_at = time.time()
    while time.time() - started_at < NGROK_DISCOVERY_TIMEOUT_S:
        uri = await fetch_ngrok_redirect_uri(port)
        if uri:
            return uri
        time.sleep(NGROK_DISCOVERY_POLL_S)
    return None

async def discover_and_save_random_ngrok_redirect_uri(port: int) -> None:
    redirect_uri = await wait_for_random_ngrok_redirect_uri(port)
    if not redirect_uri:
        sys.stdout.write(
            "Could not discover the random ngrok URL from the local ngrok API.\n"
            "After ngrok starts, copy the HTTPS forwarding URL, append /callback, "
            "register it in Slack, and set OPENWIKI_HTTPS_OAUTH_REDIRECT_URI to that callback URL.\n\n"
        )
        return
        
    await save_openwiki_env({
        OAUTH_CALLBACK_PORT_ENV_KEY: str(port),
        HTTPS_OAUTH_REDIRECT_URI_ENV_KEY: redirect_uri,
    })
    sys.stdout.write(
        f"Discovered ngrok redirect URL: {redirect_uri}\n"
        f"Saved {HTTPS_OAUTH_REDIRECT_URI_ENV_KEY}={redirect_uri}\n"
        f"Register this Slack redirect URL: {redirect_uri}\n\n"
    )

async def start_ngrok_tunnel(port: int = DEFAULT_CALLBACK_PORT, url: Optional[str] = None) -> Dict[str, Any]:
    validated_port = validate_port(port)
    normalized = normalize_ngrok_url(url) if url else None
    
    if normalized:
        await save_openwiki_env({
            OAUTH_CALLBACK_PORT_ENV_KEY: str(validated_port),
            HTTPS_OAUTH_REDIRECT_URI_ENV_KEY: normalized["redirectUri"],
        })
        sys.stdout.write(
            f"Saved {HTTPS_OAUTH_REDIRECT_URI_ENV_KEY}={normalized['redirectUri']}\n"
            f"Saved {OAUTH_CALLBACK_PORT_ENV_KEY}={validated_port}\n"
            f"Register this Slack redirect URL: {normalized['redirectUri']}\n"
            f"Starting ngrok: ngrok http {validated_port} --url {normalized['baseUrl']}\n\n"
        )
    else:
        await save_openwiki_env({
            OAUTH_CALLBACK_PORT_ENV_KEY: str(validated_port),
            HTTPS_OAUTH_REDIRECT_URI_ENV_KEY: "",
        })
        sys.stdout.write(
            f"Saved {OAUTH_CALLBACK_PORT_ENV_KEY}={validated_port}\n"
            f"Cleared {HTTPS_OAUTH_REDIRECT_URI_ENV_KEY}; ngrok will choose the URL.\n"
            "Starting ngrok with a random HTTPS forwarding URL.\n"
            f"Starting ngrok: ngrok http {validated_port}\n\n"
        )
        
    args = ["ngrok", "http", str(validated_port)]
    if normalized:
        args.extend(["--url", normalized["baseUrl"]])
        
    try:
        proc = subprocess.Popen(args, stdout=sys.stdout, stderr=sys.stderr)
    except Exception as e:
        raise RuntimeError(f"Could not start ngrok: {str(e)}")
        
    if not normalized:
        await discover_and_save_random_ngrok_redirect_uri(validated_port)
        
    try:
        proc.wait()
    except KeyboardInterrupt:
        proc.terminate()
        
    return {
        "baseUrl": normalized["baseUrl"] if normalized else "",
        "port": validated_port,
        "redirectUri": normalized["redirectUri"] if normalized else "",
    }
