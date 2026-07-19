import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Union
from openwiki_py.constants import OPEN_WIKI_DIR
from openwiki_py.openwiki_home import ensure_openwiki_home, openwiki_home_dir
from openwiki_py.fs_errors import is_file_not_found_error

openwiki_onboarding_path = openwiki_home_dir / "onboarding.json"
openwiki_instructions_path = openwiki_home_dir / "INSTRUCTIONS.md"
REPOSITORY_INSTRUCTIONS_FILE = "INSTRUCTIONS.md"

def create_empty_onboarding_config() -> Dict[str, Any]:
    return {
        "sourceInstances": [],
        "sources": {},
        "version": 1,
    }

async def read_openwiki_onboarding_config() -> Dict[str, Any]:
    ensure_openwiki_home()
    try:
        with open(openwiki_onboarding_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        config = normalize_onboarding_config(data)
        wiki_goal = await read_wiki_instructions()
        if wiki_goal:
            config["wikiGoal"] = wiki_goal
        return config
    except Exception as error:
        if is_file_not_found_error(error):
            wiki_goal = await read_wiki_instructions()
            if wiki_goal:
                config = create_empty_onboarding_config()
                config["wikiGoal"] = wiki_goal
                return config
            return create_empty_onboarding_config()
        raise error

async def save_openwiki_onboarding_config(config: Dict[str, Any]) -> None:
    ensure_openwiki_home()
    normalized_config = normalize_onboarding_config(config)
    wiki_goal = normalized_config.get("wikiGoal")
    
    # Extract JSON config to save to onboarding.json (exclude wikiGoal)
    json_config = {k: v for k, v in normalized_config.items() if k != "wikiGoal"}
    
    # Save onboarding.json
    openwiki_onboarding_path.write_text(json.dumps(json_config, indent=2) + "\n", encoding="utf-8")
    openwiki_onboarding_path.chmod(0o600)
    
    if wiki_goal and wiki_goal.strip():
        openwiki_instructions_path.write_text(wiki_goal.strip() + "\n", encoding="utf-8")
        openwiki_instructions_path.chmod(0o600)

def save_openwiki_onboarding_config_sync(config: Dict[str, Any]) -> None:
    ensure_openwiki_home()
    normalized_config = normalize_onboarding_config(config)
    wiki_goal = normalized_config.get("wikiGoal")
    
    # Extract JSON config to save to onboarding.json (exclude wikiGoal)
    json_config = {k: v for k, v in normalized_config.items() if k != "wikiGoal"}
    
    # Save onboarding.json
    openwiki_onboarding_path.write_text(json.dumps(json_config, indent=2) + "\n", encoding="utf-8")
    openwiki_onboarding_path.chmod(0o600)
    
    if wiki_goal and wiki_goal.strip():
        openwiki_instructions_path.write_text(wiki_goal.strip() + "\n", encoding="utf-8")
        openwiki_instructions_path.chmod(0o600)

def get_repository_wiki_instructions_path(repo_root: Union[str, Path]) -> Path:
    return Path(repo_root) / OPEN_WIKI_DIR / REPOSITORY_INSTRUCTIONS_FILE

async def read_repository_wiki_instructions(repo_root: Union[str, Path]) -> Optional[str]:
    try:
        path = get_repository_wiki_instructions_path(repo_root)
        content = path.read_text(encoding="utf-8").strip()
        return content if len(content) > 0 else None
    except Exception as error:
        if is_file_not_found_error(error):
            return None
        raise error

def read_repository_wiki_instructions_sync(repo_root: Union[str, Path]) -> Optional[str]:
    path = get_repository_wiki_instructions_path(repo_root)
    if not path.exists():
        return None
    content = path.read_text(encoding="utf-8").strip()
    return content if len(content) > 0 else None

async def save_repository_wiki_instructions(repo_root: Union[str, Path], wiki_goal: str) -> None:
    instructions_path = get_repository_wiki_instructions_path(repo_root)
    instructions_path.parent.mkdir(parents=True, exist_ok=True)
    instructions_path.write_text(wiki_goal.strip() + "\n", encoding="utf-8")
    instructions_path.chmod(0o644)

def is_onboarding_complete(config: Dict[str, Any]) -> bool:
    # Note: this intentionally does not also require an ingestionSchedule
    # (or code mode) to be present. This TUI's IngestionScreen has no
    # scheduling step, so ingestionSchedule can never be set through any
    # currently-implemented UI path -- requiring it here would mean personal
    # mode onboarding could never be considered complete, forcing onboarding
    # to re-run on every restart no matter what the user does.
    completed_at = config.get("completedAt")
    wiki_goal = config.get("wikiGoal")

    return bool(completed_at and wiki_goal)

def is_openwiki_onboarding_complete_sync() -> bool:
    if not openwiki_onboarding_path.exists():
        return False
    try:
        with open(openwiki_onboarding_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        config = normalize_onboarding_config(data)
        wiki_goal = read_wiki_instructions_sync()
        if wiki_goal:
            config["wikiGoal"] = wiki_goal
        return is_onboarding_complete(config)
    except Exception:
        return False

def is_repository_code_onboarding_complete_sync(repo_root: Union[str, Path]) -> bool:
    if not openwiki_onboarding_path.exists():
        return False
    try:
        with open(openwiki_onboarding_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        config = normalize_onboarding_config(data)
        if not is_code_mode_config(config):
            return False
        wiki_goal = read_repository_wiki_instructions_sync(repo_root)
        if wiki_goal:
            config["wikiGoal"] = wiki_goal
        return is_onboarding_complete(config)
    except Exception:
        return False

async def read_wiki_instructions() -> Optional[str]:
    try:
        content = openwiki_instructions_path.read_text(encoding="utf-8").strip()
        return content if len(content) > 0 else None
    except Exception as error:
        if is_file_not_found_error(error):
            return None
        raise error

def read_wiki_instructions_sync() -> Optional[str]:
    if not openwiki_instructions_path.exists():
        return None
    content = openwiki_instructions_path.read_text(encoding="utf-8").strip()
    return content if len(content) > 0 else None

def is_code_mode_config(config: Dict[str, Any]) -> bool:
    mode_id = config.get("modeId") or config.get("templateId")
    return mode_id == "code"

def normalize_source_schedule_config(value: Any) -> Dict[str, Any]:
    if not isinstance(value, dict):
        return {
            "description": "",
            "expression": "",
            "updatedAt": "1970-01-01T00:00:00.000Z",
        }
    return {
        "description": value.get("description", "") if isinstance(value.get("description"), str) else "",
        "expression": value.get("expression", "") if isinstance(value.get("expression"), str) else "",
        "launchAgentPath": value.get("launchAgentPath") if isinstance(value.get("launchAgentPath"), str) else None,
        "pausedAt": value.get("pausedAt") if isinstance(value.get("pausedAt"), str) else None,
        "updatedAt": value.get("updatedAt", "1970-01-01T00:00:00.000Z") if isinstance(value.get("updatedAt"), str) else "1970-01-01T00:00:00.000Z",
        "warning": value.get("warning") if isinstance(value.get("warning"), str) else None,
    }

def normalize_source_config(value: Dict[str, Any]) -> Dict[str, Any]:
    res: Dict[str, Any] = {}
    if isinstance(value.get("connectedAt"), str):
        res["connectedAt"] = value["connectedAt"]
    if isinstance(value.get("connectorConfig"), dict):
        res["connectorConfig"] = value["connectorConfig"]
    if isinstance(value.get("ingestionGoal"), str):
        res["ingestionGoal"] = value["ingestionGoal"]
    if isinstance(value.get("schedule"), dict):
        res["schedule"] = normalize_source_schedule_config(value["schedule"])
    return res

def derive_legacy_sources(source_instances: List[Dict[str, Any]]) -> Dict[str, Any]:
    sources: Dict[str, Any] = {}
    for source in source_instances:
        conn_id = source.get("connectorId")
        if conn_id and conn_id not in sources:
            legacy: Dict[str, Any] = {}
            if "connectedAt" in source:
                legacy["connectedAt"] = source["connectedAt"]
            if "connectorConfig" in source:
                legacy["connectorConfig"] = source["connectorConfig"]
            if "ingestionGoal" in source:
                legacy["ingestionGoal"] = source["ingestionGoal"]
            sources[conn_id] = legacy
    return sources

def create_source_instance_id(connector_id: str, index: int) -> str:
    return f"{connector_id}-{index + 1}"

def normalize_power_management_config(value: Any) -> Optional[Dict[str, Any]]:
    if not isinstance(value, dict) or not isinstance(value.get("pmset"), dict):
        return None
    pmset = value["pmset"]
    return {
        "pmset": {
            "days": pmset.get("days", "") if isinstance(pmset.get("days"), str) else "",
            "enabled": pmset.get("enabled", False) if isinstance(pmset.get("enabled"), bool) else False,
            "sleepTime": pmset.get("sleepTime", "") if isinstance(pmset.get("sleepTime"), str) else "",
            "updatedAt": pmset.get("updatedAt", "1970-01-01T00:00:00.000Z") if isinstance(pmset.get("updatedAt"), str) else "1970-01-01T00:00:00.000Z",
            "wakeTime": pmset.get("wakeTime", "") if isinstance(pmset.get("wakeTime"), str) else "",
            "warning": pmset.get("warning") if isinstance(pmset.get("warning"), str) else None,
        }
    }

def is_known_connector_id(value: str) -> bool:
    return value in ("git-repo", "google", "hackernews", "notion", "slack", "web-search", "x")

def normalize_onboarding_config(value: Any) -> Dict[str, Any]:
    if not isinstance(value, dict):
        return create_empty_onboarding_config()
        
    config = create_empty_onboarding_config()
    
    if isinstance(value.get("completedAt"), str):
        config["completedAt"] = value["completedAt"]
    if isinstance(value.get("wikiGoal"), str):
        config["wikiGoal"] = value["wikiGoal"]
    if isinstance(value.get("modeId"), str):
        config["modeId"] = value["modeId"]
    if isinstance(value.get("modeName"), str):
        config["modeName"] = value["modeName"]
        
    # fallback to templateId/templateName
    if isinstance(value.get("templateId"), str):
        config["templateId"] = value["templateId"]
        if "modeId" not in config:
            config["modeId"] = value["templateId"]
    if isinstance(value.get("templateName"), str):
        config["templateName"] = value["templateName"]
        if "modeName" not in config:
            config["modeName"] = value["templateName"]
            
    if isinstance(value.get("ingestionSchedule"), dict):
        config["ingestionSchedule"] = normalize_source_schedule_config(value["ingestionSchedule"])
        
    if isinstance(value.get("powerManagement"), dict):
        pm = normalize_power_management_config(value["powerManagement"])
        if pm:
            config["powerManagement"] = pm
            
    sources = value.get("sources", {}) if isinstance(value.get("sources"), dict) else {}
    for source_id, source_val in sources.items():
        if is_known_connector_id(source_id) and isinstance(source_val, dict):
            config["sources"][source_id] = normalize_source_config(source_val)
            
    source_instances = value.get("sourceInstances", [])
    if isinstance(source_instances, list):
        for source_val in source_instances:
            if not isinstance(source_val, dict) or not isinstance(source_val.get("connectorId"), str):
                continue
            conn_id = source_val["connectorId"]
            if not is_known_connector_id(conn_id):
                continue
            
            idx = len(config["sourceInstances"])
            instance_id = source_val.get("id")
            if not isinstance(instance_id, str) or not instance_id.strip():
                instance_id = create_source_instance_id(conn_id, idx)
                
            instance = normalize_source_config(source_val)
            instance["connectorId"] = conn_id
            instance["id"] = instance_id
            if isinstance(source_val.get("name"), str):
                instance["name"] = source_val["name"]
            config["sourceInstances"].append(instance)
            
    if len(config["sourceInstances"]) == 0:
        for connector_id, source_config in config["sources"].items():
            if is_known_connector_id(connector_id) and source_config:
                config["sourceInstances"].append({
                    **source_config,
                    "connectorId": connector_id,
                    "id": connector_id,
                })
                
    if not config.get("ingestionSchedule"):
        for instance in config["sourceInstances"]:
            if instance.get("schedule"):
                config["ingestionSchedule"] = instance["schedule"]
                break
                
    config["sourceInstances"] = [
        {k: v for k, v in instance.items() if k != "schedule"}
        for instance in config["sourceInstances"]
    ]
    config["sources"] = derive_legacy_sources(config["sourceInstances"])
    
    return config
