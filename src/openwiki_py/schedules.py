import datetime
from typing import Any, Dict, List
from croniter import croniter  # type: ignore[import-untyped]
from cron_descriptor import get_description  # type: ignore[import-untyped]

def validate_cron_expression(expression: str) -> Dict[str, Any]:
    expr = expression.strip()
    if not expr:
        return {
            "error": "Enter a cron expression like 0 2 * * *.",
            "expression": expr,
            "valid": False,
        }
        
    # Split into fields
    parts = expr.split()
    if len(parts) < 5 or len(parts) > 6:
        return {
            "error": "Cron expression must have 5 or 6 fields.",
            "expression": expr,
            "valid": False,
        }
        
    try:
        croniter(expr)
        desc = get_description(expr)
        return {
            "description": desc,
            "expression": expr,
            "valid": True,
        }
    except Exception as e:
        return {
            "error": str(e),
            "expression": expr,
            "valid": False,
        }

def describe_cron_expression(expression: str) -> str:
    return get_description(expression)

def get_suggested_cron_expression(config: Dict[str, Any]) -> str:
    sched = config.get("ingestionSchedule") or {}
    return sched.get("expression") or "0 2 * * *"

async def install_connector_schedule(connector_id: str, cron_expression: str, cwd: str) -> Dict[str, Any]:
    validation = validate_cron_expression(cron_expression)
    if not validation["valid"]:
        raise ValueError(validation["error"])
        
    return {
        "description": validation["description"],
        "expression": validation["expression"],
        "warning": "Schedule saved, but native installation is currently macOS-only.",
    }

async def list_connector_schedules(config: Dict[str, Any]) -> List[Dict[str, Any]]:
    sched = config.get("ingestionSchedule")
    if not sched:
        return []
        
    return [
        {
            "description": sched.get("description", ""),
            "displayName": "All ingestion",
            "expression": sched.get("expression", ""),
            "launchAgentLoaded": False if sched.get("pausedAt") else False,
            "launchAgentPath": sched.get("launchAgentPath"),
            "launchAgentPlistExists": False,
            "pausedAt": sched.get("pausedAt"),
            "sourceInstanceId": "all",
            "updatedAt": sched.get("updatedAt", ""),
            "warning": sched.get("warning"),
        }
    ]

async def pause_connector_schedules(config: Dict[str, Any], target: str) -> Dict[str, Any]:
    sched = config.get("ingestionSchedule")
    if target != "all" or not sched or sched.get("pausedAt"):
        return {
            "config": config,
            "connectorIds": [],
            "skippedConnectorIds": [target],
            "warnings": [],
        }
        
    next_config = clone_onboarding_config(config)
    next_config["ingestionSchedule"]["pausedAt"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    next_config["ingestionSchedule"]["updatedAt"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    
    reconciled = await reconcile_openwiki_power_schedule(next_config)
    return {
        "config": reconciled["config"],
        "connectorIds": ["all"],
        "powerSchedule": reconciled.get("powerSchedule"),
        "skippedConnectorIds": [],
        "warnings": [reconciled["powerSchedule"]["warning"]] if reconciled.get("powerSchedule", {}).get("warning") else [],
    }

async def resume_connector_schedules(config: Dict[str, Any], cwd: str, target: str) -> Dict[str, Any]:
    sched = config.get("ingestionSchedule")
    if target != "all" or not sched or not sched.get("pausedAt"):
        return {
            "config": config,
            "connectorIds": [],
            "skippedConnectorIds": [target],
            "warnings": [],
        }
        
    result = await install_connector_schedule("git-repo", sched["expression"], cwd)
    next_config = clone_onboarding_config(config)
    next_config["ingestionSchedule"] = {
        "description": result["description"],
        "expression": result["expression"],
        "launchAgentPath": result.get("launchAgentPath"),
        "updatedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "warning": result.get("warning"),
    }
    
    reconciled = await reconcile_openwiki_power_schedule(next_config)
    return {
        "config": reconciled["config"],
        "connectorIds": ["all"],
        "powerSchedule": reconciled.get("powerSchedule"),
        "skippedConnectorIds": [],
        "warnings": [w for w in [result.get("warning"), reconciled.get("powerSchedule", {}).get("warning")] if w],
    }

async def delete_connector_schedules(config: Dict[str, Any], target: str) -> Dict[str, Any]:
    sched = config.get("ingestionSchedule")
    if target != "all" or not sched:
        return {
            "config": config,
            "connectorIds": [],
            "skippedConnectorIds": [target],
            "warnings": [],
        }
        
    next_config = clone_onboarding_config(config)
    if "ingestionSchedule" in next_config:
        del next_config["ingestionSchedule"]
        
    reconciled = await reconcile_openwiki_power_schedule(next_config)
    return {
        "config": reconciled["config"],
        "connectorIds": ["all"],
        "powerSchedule": reconciled.get("powerSchedule"),
        "skippedConnectorIds": [],
        "warnings": [reconciled["powerSchedule"]["warning"]] if reconciled.get("powerSchedule", {}).get("warning") else [],
    }

async def install_openwiki_power_schedule(config: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "days": "MTWRFSU",
        "enabled": False,
        "sleepTime": "",
        "wakeTime": "",
        "warning": "Wake setup is currently macOS-only.",
    }

async def cancel_openwiki_power_schedule() -> Dict[str, Any]:
    return {
        "days": "",
        "enabled": False,
        "sleepTime": "",
        "wakeTime": "",
        "warning": "Wake setup is currently macOS-only.",
    }

async def reconcile_openwiki_power_schedule(config: Dict[str, Any]) -> Dict[str, Any]:
    pmset = config.get("powerManagement", {}).get("pmset")
    if not pmset:
        return {"config": config}
        
    active = config.get("ingestionSchedule") and not config["ingestionSchedule"].get("pausedAt")
    if not active:
        if not pmset.get("enabled"):
            return {"config": config}
            
        result = await cancel_openwiki_power_schedule()
        next_config = clone_onboarding_config(config)
        next_config["powerManagement"]["pmset"] = {
            "days": pmset.get("days", ""),
            "enabled": False,
            "sleepTime": pmset.get("sleepTime", ""),
            "updatedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "wakeTime": pmset.get("wakeTime", ""),
            "warning": result["warning"],
        }
        return {
            "config": next_config,
            "powerSchedule": result,
        }
        
    result = await install_openwiki_power_schedule(config)
    next_config = clone_onboarding_config(config)
    next_config["powerManagement"]["pmset"] = {
        "days": result["days"],
        "enabled": result["enabled"],
        "sleepTime": result["sleepTime"],
        "updatedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "wakeTime": result["wakeTime"],
        "warning": result["warning"],
    }
    return {
        "config": next_config,
        "powerSchedule": result,
    }

def clone_onboarding_config(config: Dict[str, Any]) -> Dict[str, Any]:
    import copy
    return copy.deepcopy(config)

def format_schedule_mutation_result(action: str, result: Dict[str, Any]) -> str:
    connector_ids = result.get("connectorIds") or []
    skipped = result.get("skippedConnectorIds") or []
    
    past = action + "d" if action.endswith("e") else action + "ed"
    ing = action[:-1] + "ing" if action.endswith("e") else action + "ing"
    
    lines = []
    if connector_ids:
        lines.append(f"Successfully {past} schedule for: {', '.join(connector_ids)}")
    if skipped:
        lines.append(f"Skipped {ing} schedule for (no active schedule found): {', '.join(skipped)}")
    for w in result.get("warnings") or []:
        lines.append(f"Warning: {w}")
    return "\n".join(lines) + "\n"
