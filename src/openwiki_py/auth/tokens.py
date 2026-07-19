import os
import time
import requests
import datetime
from typing import Any, Dict, Optional
from openwiki_py.auth.providers import get_auth_provider
from openwiki_py.env import load_openwiki_env_sync, save_openwiki_env_sync

REFRESH_EXPIRY_SKEW_MS = 60000

def get_oauth_access_token(provider_id: str) -> str:
    """Retrieves a cached OAuth access token, refreshing it if expired."""
    load_openwiki_env_sync()
    provider = get_auth_provider(provider_id)
    token_mapping = provider["tokenMapping"]
    access_token_key = token_mapping["accessTokenEnvKey"]
    access_token = os.environ.get(access_token_key)
    
    if access_token and not is_oauth_access_token_expired(provider_id):
        return access_token
        
    return refresh_oauth_access_token(provider_id)

def refresh_oauth_access_token(provider_id: str) -> str:
    """Requests a refreshed access token from the provider's token endpoint."""
    load_openwiki_env_sync()
    provider = get_auth_provider(provider_id)
    token_mapping = provider["tokenMapping"]
    access_token_key = token_mapping["accessTokenEnvKey"]
    refresh_token_key = token_mapping.get("refreshTokenEnvKey")
    refresh_token = os.environ.get(refresh_token_key) if refresh_token_key else None
    
    client_id_key = provider.get("clientIdEnvKey") or token_mapping.get("clientIdEnvKey")
    client_id = os.environ.get(client_id_key) if client_id_key else None
    
    client_secret_key = provider.get("clientSecretEnvKey")
    client_secret = os.environ.get(client_secret_key) if client_secret_key else None
    
    if not refresh_token_key or not refresh_token:
        raise ValueError(f"{provider['displayName']} refresh token is required for OAuth refresh.")
        
    if not client_id:
        raise ValueError(f"{provider['displayName']} client id is required for OAuth refresh.")
        
    if provider.get("clientAuth") == "client_secret_post" and not client_secret:
        raise ValueError(f"{client_secret_key} is required to refresh {provider['displayName']} access.")
        
    token_url = provider.get("tokenUrl")
    if not token_url:
        raise ValueError(f"{provider['displayName']} OAuth token endpoint is unknown.")
        
    data = {
        "client_id": client_id,
        "grant_type": "refresh_token",
        "refresh_token": refresh_token,
    }
    
    if provider.get("clientAuth") == "client_secret_post":
        data["client_secret"] = client_secret or ""
        
    res = requests.post(token_url, data=data, headers={"Accept": "application/json"})
    if not res.ok:
        raise RuntimeError(f"{provider['displayName']} token refresh failed: {res.status_code} {res.text}")
        
    token_response = res.json()
    updates = map_token_response(provider, client_id, token_response)
    save_openwiki_env_sync(updates)
    
    return updates[access_token_key]

def is_oauth_access_token_expired(provider_id: str) -> bool:
    """Checks if the cached access token for the provider is expired."""
    provider = get_auth_provider(provider_id)
    expires_at_key = provider["tokenMapping"].get("expiresAtEnvKey")
    expires_at = os.environ.get(expires_at_key) if expires_at_key else None
    
    if not expires_at:
        return False
        
    try:
        # Parse ISO date (e.g. 2026-07-19T04:22:43Z)
        if expires_at.endswith("Z"):
            expires_at = expires_at[:-1] + "+00:00"
        dt = datetime.datetime.fromisoformat(expires_at)
        timestamp = dt.timestamp()
    except Exception:
        return True
        
    return timestamp <= time.time() + (REFRESH_EXPIRY_SKEW_MS / 1000.0)

def get_oauth_provider_id_for_access_token_env_key(env_key: str) -> Optional[str]:
    """Resolves the provider ID associated with a given access token environment variable."""
    for pid in ["gmail", "notion", "slack", "x"]:
        provider = get_auth_provider(pid)
        if provider["tokenMapping"]["accessTokenEnvKey"] == env_key:
            return pid
    return None

def map_token_response(provider: Dict[str, Any], client_id: str, token_response: Dict[str, Any]) -> Dict[str, str]:
    """Extracts credentials updates from the raw OAuth server token response."""
    pid = provider["id"]
    
    # Slack returns token response nested under authed_user block
    target = token_response.get("authed_user", token_response) if pid == "slack" else token_response
    
    access_token = target.get("access_token")
    refresh_token = target.get("refresh_token")
    expires_in = target.get("expires_in")
    token_type = target.get("token_type")
    
    if not isinstance(access_token, str) or not access_token:
        raise ValueError(f"{provider['displayName']} token refresh did not return an access token.")
        
    token_mapping = provider["tokenMapping"]
    updates = {
        token_mapping["accessTokenEnvKey"]: access_token
    }
    
    ref_key = token_mapping.get("refreshTokenEnvKey")
    if ref_key and refresh_token:
        updates[ref_key] = refresh_token
        
    type_key = token_mapping.get("tokenTypeEnvKey")
    if type_key and token_type:
        updates[type_key] = token_type
        
    expires_key = token_mapping.get("expiresAtEnvKey")
    if expires_key and isinstance(expires_in, (int, float)):
        expires_at = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(seconds=expires_in)
        updates[expires_key] = expires_at.isoformat()
        
    client_id_key = token_mapping.get("clientIdEnvKey")
    if client_id_key:
        updates[client_id_key] = client_id
        
    return updates
