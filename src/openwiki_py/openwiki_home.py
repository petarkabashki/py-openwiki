import os
import re
from pathlib import Path

openwiki_home_dir = Path.home() / ".openwiki"
openwiki_connectors_dir = openwiki_home_dir / "connectors"
openwiki_local_wiki_dir = openwiki_home_dir / "wiki"
openwiki_skills_dir = openwiki_home_dir / "skills"

def get_connector_dir(connector_id: str) -> Path:
    return openwiki_connectors_dir / connector_id

def get_connector_config_path(connector_id: str) -> Path:
    return get_connector_dir(connector_id) / "config.json"

def get_connector_state_path(connector_id: str) -> Path:
    return get_connector_dir(connector_id) / "state.json"

def get_connector_raw_dir(connector_id: str) -> Path:
    return get_connector_dir(connector_id) / "raw"

def get_connector_logs_dir(connector_id: str) -> Path:
    return get_connector_dir(connector_id) / "logs"

def ensure_openwiki_home() -> None:
    openwiki_home_dir.mkdir(parents=True, exist_ok=True)
    os.chmod(openwiki_home_dir, 0o700)
    
    openwiki_connectors_dir.mkdir(parents=True, exist_ok=True)
    os.chmod(openwiki_connectors_dir, 0o700)
    
    openwiki_local_wiki_dir.mkdir(parents=True, exist_ok=True)
    os.chmod(openwiki_local_wiki_dir, 0o700)
    
    openwiki_skills_dir.mkdir(parents=True, exist_ok=True)
    os.chmod(openwiki_skills_dir, 0o700)

def ensure_connector_home(connector_id: str) -> None:
    assert_safe_connector_id(connector_id)
    ensure_openwiki_home()
    
    conn_dir = get_connector_dir(connector_id)
    conn_dir.mkdir(parents=True, exist_ok=True)
    os.chmod(conn_dir, 0o700)
    
    raw_dir = get_connector_raw_dir(connector_id)
    raw_dir.mkdir(parents=True, exist_ok=True)
    os.chmod(raw_dir, 0o700)
    
    logs_dir = get_connector_logs_dir(connector_id)
    logs_dir.mkdir(parents=True, exist_ok=True)
    os.chmod(logs_dir, 0o700)

def assert_safe_connector_id(connector_id: str) -> None:
    if not re.match(r"^[a-z][a-z0-9-]{0,63}$", connector_id):
        raise ValueError(f"Invalid connector ID: {connector_id}")

def resolve_connector_raw_path(
    connector_id: str,
    relative_path: str,
) -> Path:
    assert_safe_connector_id(connector_id)
    raw_dir = get_connector_raw_dir(connector_id).resolve()
    # Using Path.joinpath / resolve to ensure safety against directory traversal
    resolved = (raw_dir / relative_path).resolve()
    
    # Check if resolved path is still inside raw_dir
    # Note: resolved must start with raw_dir path
    if resolved != raw_dir and not str(resolved).startswith(str(raw_dir) + os.sep):
        raise ValueError("Raw item path must stay inside the connector raw directory.")
        
    return resolved
