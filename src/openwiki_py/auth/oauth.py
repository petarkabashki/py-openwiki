import http.server
import threading
import urllib.parse
import os
import secrets
import hashlib
import base64
import requests
import datetime
import sys
import webbrowser
from typing import Any, Dict, Optional, cast
from openwiki_py.auth.providers import get_auth_provider
from openwiki_py.env import load_openwiki_env, save_openwiki_env

CALLBACK_HOST = "127.0.0.1"
DEFAULT_CALLBACK_PORT = 53682

class OAuthCallbackHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        pass

    def do_GET(self) -> None:
        query = urllib.parse.urlparse(self.path).query
        params = urllib.parse.parse_qs(query)
        
        server = cast(OAuthCallbackServer, self.server)
        
        error = params.get("error")
        if error:
            self.send_response(400)
            self.send_header("Content-Type", "text/plain")
            self.end_headers()
            self.wfile.write(b"OpenWiki authorization failed. You can close this tab.")
            server.oauth_error = error[0]
            server.event.set()
            return
            
        code = params.get("code")
        state = params.get("state")
        
        if not code or not state:
            self.send_response(400)
            self.send_header("Content-Type", "text/plain")
            self.end_headers()
            self.wfile.write(b"OpenWiki authorization callback was missing required data.")
            server.oauth_error = "Missing code or state"
            server.event.set()
            return
            
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        self.wfile.write(b"OpenWiki authorization complete. You can close this tab.")
        server.oauth_result = f"{state[0]}:{code[0]}"
        server.event.set()

class OAuthCallbackServer(http.server.HTTPServer):
    def __init__(self, server_address: tuple, RequestHandlerClass: type) -> None:
        super().__init__(server_address, RequestHandlerClass)
        self.event = threading.Event()
        self.oauth_result: Optional[str] = None
        self.oauth_error: Optional[str] = None

def run_oauth_callback_server(port: int = DEFAULT_CALLBACK_PORT) -> str:
    """Spins up a temporary local HTTP server to receive OAuth redirect callback credentials."""
    server = OAuthCallbackServer((CALLBACK_HOST, port), OAuthCallbackHandler)
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()
    
    try:
        completed = server.event.wait(timeout=120)  # 2 minute timeout
        if not completed:
            raise TimeoutError("OAuth login flow timed out waiting for redirect browser callback.")
        if server.oauth_error:
            raise Exception(f"OAuth callback error: {server.oauth_error}")
        if not server.oauth_result:
            raise Exception("No OAuth result returned.")
        return server.oauth_result
    finally:
        server.shutdown()
        server.server_close()
        server_thread.join()

def create_random_url_token(length: int = 32) -> str:
    return secrets.token_urlsafe(length)[:length]

def create_code_challenge(verifier: str) -> str:
    sha256 = hashlib.sha256(verifier.encode('utf-8')).digest()
    challenge = base64.urlsafe_b64encode(sha256).decode('utf-8').rstrip('=')
    return challenge

def get_oauth_authorization_url(provider_id: str, redirect_uri: str, state: str) -> str:
    """Returns the authorization URL for the specified OAuth provider."""
    if provider_id == "slack":
        client_id = os.environ.get("OPENWIKI_SLACK_CLIENT_ID", "mock-slack-client")
        scopes = "channels:read,groups:read,users:read,chat:write"
        return (
            "https://slack.com/oauth/v2/authorize?"
            f"client_id={client_id}&"
            f"user_scope={scopes}&"
            f"redirect_uri={urllib.parse.quote(redirect_uri)}&"
            f"state={state}"
        )
    elif provider_id in ("google", "gmail"):
        client_id = os.environ.get("OPENWIKI_GOOGLE_CLIENT_ID", "mock-google-client")
        scopes = "https://www.googleapis.com/auth/gmail.readonly"
        return (
            "https://accounts.google.com/o/oauth2/v2/auth?"
            f"client_id={client_id}&"
            f"response_type=code&"
            f"scope={urllib.parse.quote(scopes)}&"
            f"redirect_uri={urllib.parse.quote(redirect_uri)}&"
            f"state={state}&"
            "access_type=offline&prompt=consent"
        )
    return (
        "https://auth.openai.com/oauth/authorize?"
        "client_id=mock-openai-client&"
        "response_type=code&"
        f"redirect_uri={urllib.parse.quote(redirect_uri)}&"
        f"state={state}"
    )

def discover_protected_resource_metadata(resource_url: str) -> dict:
    url = urllib.parse.urlparse(resource_url)
    origin = f"{url.scheme}://{url.netloc}"
    candidates = [
        f"{origin}/.well-known/oauth-protected-resource{url.path}",
        f"{origin}/.well-known/oauth-protected-resource",
    ]
    for candidate in candidates:
        try:
            res = requests.get(candidate)
            if res.ok:
                return res.json()
        except Exception:
            pass
    raise RuntimeError("Could not discover MCP protected resource metadata.")

def discover_authorization_server_metadata(issuer: str) -> dict:
    issuer_url = urllib.parse.urlparse(issuer)
    origin = f"{issuer_url.scheme}://{issuer_url.netloc}"
    candidates = [
        f"{origin}/.well-known/oauth-authorization-server{issuer_url.path}",
        f"{origin}/.well-known/openid-configuration{issuer_url.path}",
        f"{origin}/.well-known/oauth-authorization-server",
        f"{origin}/.well-known/openid-configuration",
    ]
    for candidate in candidates:
        try:
            res = requests.get(candidate)
            if res.ok:
                return res.json()
        except Exception:
            pass
    raise RuntimeError("Could not discover OAuth authorization server metadata.")

def register_mcp_oauth_client(provider: Dict[str, Any], redirect_uri: str) -> Dict[str, Any]:
    resource_url = provider.get("mcpResourceUrl")
    if not resource_url:
        raise ValueError("MCP OAuth provider requires a resource URL.")
        
    protected_metadata = discover_protected_resource_metadata(resource_url)
    auth_servers = protected_metadata.get("authorization_servers") or []
    if not auth_servers:
        raise RuntimeError(f"{provider.get('displayName')} did not advertise an authorization server.")
        
    auth_server = auth_servers[0]
    auth_metadata = discover_authorization_server_metadata(auth_server)
    
    auth_endpoint = auth_metadata.get("authorization_endpoint")
    token_endpoint = auth_metadata.get("token_endpoint")
    registration_endpoint = auth_metadata.get("registration_endpoint")
    
    if not auth_endpoint or not token_endpoint or not registration_endpoint:
        raise RuntimeError(f"{provider.get('displayName')} OAuth discovery did not return required endpoints.")
        
    res = requests.post(
        registration_endpoint,
        json={
            "client_name": "OpenWiki",
            "grant_types": ["authorization_code", "refresh_token"],
            "redirect_uris": [redirect_uri],
            "response_types": ["code"],
            "token_endpoint_auth_method": "none",
        },
        headers={"Content-Type": "application/json"}
    )
    if not res.ok:
        raise RuntimeError(f"{provider.get('displayName')} dynamic client registration failed: {res.status_code}")
        
    reg_data = res.json()
    client_id = reg_data.get("client_id")
    if not client_id:
        raise RuntimeError(f"{provider.get('displayName')} dynamic client registration did not return a client_id.")
        
    return {
        "authUrl": auth_endpoint,
        "clientAuth": "none",
        "clientId": client_id,
        "tokenUrl": token_endpoint,
    }

def get_callback_port() -> int:
    port_str = os.environ.get("OPENWIKI_OAUTH_CALLBACK_PORT")
    if port_str:
        try:
            return int(port_str)
        except ValueError:
            pass
    return DEFAULT_CALLBACK_PORT

def get_provider_redirect_uri(provider: Dict[str, Any], local_redirect_uri: str) -> str:
    env_redirect = os.environ.get("OPENWIKI_HTTPS_OAUTH_REDIRECT_URI")
    return env_redirect if env_redirect else local_redirect_uri

def create_authorization_url(provider: Dict[str, Any], registration: Dict[str, Any], redirect_uri: str, state: str, code_challenge: str) -> str:
    url_parts = urllib.parse.urlparse(registration["authUrl"])
    query = urllib.parse.parse_qs(url_parts.query)
    
    query["client_id"] = [registration["clientId"]]
    query["redirect_uri"] = [redirect_uri]
    query["response_type"] = ["code"]
    query["state"] = [state]
    query["code_challenge"] = [code_challenge]
    query["code_challenge_method"] = ["S256"]
    
    scopes = provider.get("scopes") or []
    if scopes:
        query["scope"] = [" ".join(scopes)]
        
    extra = provider.get("extraAuthParams") or {}
    for k, v in extra.items():
        if v:
            query[k] = [v]
            
    mcp_res = provider.get("mcpResourceUrl")
    if mcp_res:
        query["resource"] = [mcp_res]
        
    new_query = urllib.parse.urlencode(query, doseq=True)
    return urllib.parse.urlunparse((
        url_parts.scheme,
        url_parts.netloc,
        url_parts.path,
        url_parts.params,
        new_query,
        url_parts.fragment
    ))

def exchange_authorization_code(code: str, code_verifier: str, provider: Dict[str, Any], redirect_uri: str, registration: Dict[str, Any]) -> dict:
    payload = {
        "client_id": registration["clientId"],
        "code": code,
        "code_verifier": code_verifier,
        "grant_type": "authorization_code",
        "redirect_uri": redirect_uri,
    }
    if registration["clientAuth"] == "client_secret_post":
        payload["client_secret"] = registration.get("clientSecret") or ""
        
    mcp_res = provider.get("mcpResourceUrl")
    if mcp_res:
        payload["resource"] = mcp_res
        
    headers = {
        "Accept": "application/json",
        "Content-Type": "application/x-www-form-urlencoded"
    }
    res = requests.post(registration["tokenUrl"], data=payload, headers=headers)
    if not res.ok:
        raise RuntimeError(f"{provider.get('displayName')} token exchange failed: {res.status_code} {res.text}")
    return res.json()

def map_token_response(provider: Dict[str, Any], registration: Dict[str, Any], token_response: dict) -> Dict[str, str]:
    token_mapping = provider.get("tokenMapping") or {}
    
    if provider.get("id") == "slack":
        authed_user = token_response.get("authed_user") or {}
        access_token = authed_user.get("access_token")
        refresh_token = authed_user.get("refresh_token")
        expires_in = authed_user.get("expires_in")
        token_type = authed_user.get("token_type")
    else:
        access_token = token_response.get("access_token")
        refresh_token = token_response.get("refresh_token")
        expires_in = token_response.get("expires_in")
        token_type = token_response.get("token_type")
        
    if not access_token:
        raise ValueError(f"{provider.get('displayName')} did not return an access token.")
        
    access_token_env_key = token_mapping.get("accessTokenEnvKey") or ""
    updates = {
        access_token_env_key: access_token
    }
    
    refresh_token_env_key = token_mapping.get("refreshTokenEnvKey")
    if refresh_token and refresh_token_env_key:
        updates[refresh_token_env_key] = refresh_token
        
    token_type_env_key = token_mapping.get("tokenTypeEnvKey")
    if token_type and token_type_env_key:
        updates[token_type_env_key] = token_type
        
    expires_at_env_key = token_mapping.get("expiresAtEnvKey")
    if expires_in and expires_at_env_key:
        exp = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(seconds=int(expires_in))
        updates[expires_at_env_key] = exp.isoformat()
        
    client_id_env_key = token_mapping.get("clientIdEnvKey")
    if client_id_env_key:
        updates[client_id_env_key] = registration["clientId"]
        
    return updates

async def run_oauth_auth(provider_id: str, options: Optional[dict] = None) -> Dict[str, Any]:
    if options is None:
        options = {}
        
    await load_openwiki_env()
    provider = get_auth_provider(provider_id)
    
    port = get_callback_port()
    local_redirect_uri = f"http://{CALLBACK_HOST}:{port}/callback"
    redirect_uri = get_provider_redirect_uri(provider, local_redirect_uri)
    
    state = create_random_url_token()
    code_verifier = create_random_url_token(64)
    code_challenge = create_code_challenge(code_verifier)
    
    # Resolve client registration
    mcp_res = provider.get("mcpResourceUrl")
    token_mapping = provider.get("tokenMapping") or {}
    
    if mcp_res:
        registration = register_mcp_oauth_client(provider, redirect_uri)
    else:
        auth_url = provider.get("authUrl")
        token_url = provider.get("tokenUrl")
        client_id_env_key = token_mapping.get("clientIdEnvKey")
        
        if not auth_url or not token_url or not client_id_env_key:
            raise ValueError(f"{provider.get('displayName')} OAuth provider is incomplete.")
            
        client_id = os.environ.get(client_id_env_key)
        if not client_id:
            raise ValueError(f"{client_id_env_key} is required for auth.")
            
        client_secret = None
        client_secret_env_key = token_mapping.get("clientSecretEnvKey")
        if client_secret_env_key:
            client_secret = os.environ.get(client_secret_env_key)
            
        if provider.get("clientAuth") == "client_secret_post" and not client_secret:
            raise ValueError(f"{client_secret_env_key} is required for auth.")
            
        registration = {
            "authUrl": auth_url,
            "clientAuth": provider.get("clientAuth"),
            "clientId": client_id,
            "clientSecret": client_secret,
            "tokenUrl": token_url,
        }
        
    auth_url = create_authorization_url(provider, registration, redirect_uri, state, code_challenge)
    
    # Try opening browser
    opened_browser = False
    try:
        opened_browser = webbrowser.open(auth_url)
    except Exception:
        pass
        
    if not options.get("silent"):
        if opened_browser:
            sys.stdout.write(f"Opened browser for {provider.get('displayName')} authorization. Waiting for callback...\n")
        else:
            sys.stdout.write(f"Open this URL to authorize {provider.get('displayName')}:\n{auth_url}\nWaiting for callback...\n")
            
    # Wait for callback server
    state_and_code = run_oauth_callback_server(port)
    sep_idx = state_and_code.find(":")
    cb_state = state_and_code[:sep_idx]
    code = state_and_code[sep_idx+1:]
    
    if cb_state != state:
        raise ValueError("OAuth callback state did not match.")
        
    token_response = exchange_authorization_code(code, code_verifier, provider, redirect_uri, registration)
    updates = map_token_response(provider, registration, token_response)
    await save_openwiki_env(updates)
    
    return {
        "provider": provider.get("id"),
        "savedEnvKeys": list(updates.keys())
    }

def format_auth_provider_list() -> str:
    return "\n".join([
        "Available auth providers:",
        "  slack   Slack OAuth user token for user-visible conversations",
        "  gmail   Gmail read-only OAuth token",
        "  x       X/Twitter OAuth token for timelines, lists, and bookmarks",
        "  notion  Notion hosted MCP OAuth using dynamic client registration",
        "",
        "Run OAuth, create connector config, and discover MCP tools when available:",
        "  openwiki auth <provider>",
        "",
        "Advanced/retry commands:",
        "  openwiki auth configure <provider>",
        "  openwiki auth tools <provider>",
    ])
