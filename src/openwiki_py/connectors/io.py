import os
import json
import datetime
from typing import Any, Dict
from openwiki_py.openwiki_home import (
    ensure_connector_home,
    get_connector_config_path,
    get_connector_state_path,
    get_connector_raw_dir,
)

def create_run_id() -> str:
    """Returns a unique run ID based on the current ISO timestamp."""
    return datetime.datetime.now(datetime.timezone.utc).isoformat().replace(":", "-").replace(".", "-")

def read_connector_config(connector_id: str, default_config: Dict[str, Any]) -> Dict[str, Any]:
    """Reads the JSON config for a connector, merging it with default options."""
    ensure_connector_home(connector_id)
    config_path = get_connector_config_path(connector_id)
    
    if not config_path.exists():
        return default_config
        
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            # Merge dictionary configs
            merged = default_config.copy()
            merged.update(data)
            return merged
        return default_config
    except Exception:
        return default_config

def read_connector_state(connector_id: str) -> Dict[str, Any]:
    """Reads the current run execution states of a connector."""
    ensure_connector_home(connector_id)
    state_path = get_connector_state_path(connector_id)
    
    if not state_path.exists():
        return {"version": 1}
        
    try:
        with open(state_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"version": 1}

def write_connector_state(connector_id: str, state: Dict[str, Any]) -> None:
    """Saves updated run execution states back to the connector state file."""
    ensure_connector_home(connector_id)
    state_path = get_connector_state_path(connector_id)
    _write_private_json(state_path, state)

def write_raw_json(connector_id: str, run_id: str, filename: str, value: Any) -> str:
    """Writes raw ingested document data under the connector's runs path."""
    ensure_connector_home(connector_id)
    raw_dir = get_connector_raw_dir(connector_id)
    run_dir = raw_dir / run_id
    run_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    
    file_path = run_dir / filename
    _write_private_json(file_path, value)
    return str(file_path)

def update_state_with_run(state: Dict[str, Any], run: Dict[str, Any]) -> Dict[str, Any]:
    """Adds the latest run statistics to the connector runs history stack."""
    next_state = state.copy()
    next_state["lastRunAt"] = run["at"]
    runs = [run] + state.get("runs", [])
    next_state["runs"] = runs[:20]
    next_state["version"] = 1
    return next_state

def _write_private_json(file_path: Any, value: Any) -> None:
    # Ensure parent dir exists and is private
    parent = file_path.parent
    parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    
    # Write private file contents
    temp_path = str(file_path)
    with open(temp_path, "w", encoding="utf-8") as f:
        json.dump(value, f, indent=2)
        f.write("\n")
    try:
        os.chmod(temp_path, 0o600)
    except Exception:
        pass
