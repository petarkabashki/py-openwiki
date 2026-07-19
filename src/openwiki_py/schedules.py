import datetime
import sys
import os
import subprocess
from typing import Any, Dict, List, Optional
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

def install_crontab_job(cron_expression: str, cwd: str) -> Optional[str]:
    import sys
    import os
    import subprocess

    python_exe = sys.executable or "python3"
    cli_path = os.path.abspath(sys.argv[0])
    
    logs_dir = os.path.expanduser("~/.openwiki/logs")
    try:
        os.makedirs(logs_dir, exist_ok=True)
    except OSError:
        pass
    log_file = os.path.join(logs_dir, "ingestion.schedule.log")
    
    cron_line = f"{cron_expression} cd {os.path.abspath(cwd)} && {python_exe} {cli_path} ingest all --scheduled --print >> {log_file} 2>&1 # OPENWIKI CRON JOB"

    try:
        res = subprocess.run(["crontab", "-l"], capture_output=True, text=True)
        current_cron = res.stdout if res.returncode == 0 else ""
        if res.returncode != 0 and "no crontab" not in res.stderr.lower():
            return f"Failed to list crontab: {res.stderr.strip()}"
    except Exception as e:
        return f"Failed to access crontab: {str(e)}"

    lines = current_cron.splitlines()
    new_lines = []
    replaced = False
    for line in lines:
        if "# OPENWIKI CRON JOB" in line:
            new_lines.append(cron_line)
            replaced = True
        else:
            new_lines.append(line)
            
    if not replaced:
        new_lines.append(cron_line)
        
    new_cron = "\n".join(new_lines) + "\n"

    try:
        subprocess.run(["crontab", "-"], input=new_cron, text=True, check=True, capture_output=True)
        return None
    except Exception as e:
        return f"Failed to write to crontab: {str(e)}"

def remove_crontab_job() -> Optional[str]:
    import subprocess
    try:
        res = subprocess.run(["crontab", "-l"], capture_output=True, text=True)
        if res.returncode != 0:
            if "no crontab" in res.stderr.lower():
                return None
            return f"Failed to list crontab: {res.stderr.strip()}"
        current_cron = res.stdout
    except Exception as e:
        return f"Failed to access crontab: {str(e)}"

    lines = current_cron.splitlines()
    new_lines = [line for line in lines if "# OPENWIKI CRON JOB" not in line]
    
    if len(new_lines) == len(lines):
        return None
        
    if not new_lines:
        try:
            subprocess.run(["crontab", "-r"], check=True, capture_output=True)
            return None
        except Exception as e:
            return f"Failed to remove crontab: {str(e)}"

    new_cron = "\n".join(new_lines) + "\n"
    try:
        subprocess.run(["crontab", "-"], input=new_cron, text=True, check=True, capture_output=True)
        return None
    except Exception as e:
        return f"Failed to write to crontab: {str(e)}"

def get_single_cron_number(
    field: Optional[str],
    min_val: int,
    max_val: int
) -> Optional[int]:
    if not field or not field.isdigit():
        return None
    val = int(field)
    return val if min_val <= val <= max_val else None

def parse_launchd_calendar_interval(expression: str) -> Optional[Dict[str, int]]:
    parts = expression.strip().split()
    if len(parts) < 5 or len(parts) > 6:
        return None
    minute_f, hour_f, day_f, month_f, weekday_f = parts[:5]
    
    parsed_minute = get_single_cron_number(minute_f, 0, 59)
    if parsed_minute is None:
        return None
    
    interval = {"Minute": parsed_minute}
    
    parsed_hour = get_single_cron_number(hour_f, 0, 23)
    if parsed_hour is not None:
        interval["Hour"] = parsed_hour
    elif hour_f != "*":
        return None
        
    parsed_day = get_single_cron_number(day_f, 1, 31)
    if parsed_day is not None:
        interval["Day"] = parsed_day
    elif day_f != "*":
        return None
        
    parsed_month = get_single_cron_number(month_f, 1, 12)
    if parsed_month is not None:
        interval["Month"] = parsed_month
    elif month_f != "*":
        return None
        
    parsed_weekday = get_single_cron_number(weekday_f, 0, 7)
    if parsed_weekday is not None:
        interval["Weekday"] = 0 if parsed_weekday == 7 else parsed_weekday
    elif weekday_f != "*":
        return None
        
    return interval

def escape_plist(val: str) -> str:
    return val.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;").replace("'", "&apos;")

def get_launchd_domain() -> str:
    uid = os.getuid() if hasattr(os, "getuid") else 501
    return f"gui/{uid}"

def get_launch_agent_label() -> str:
    return "com.openwiki.ingestion"

def get_launch_agents_dir() -> str:
    return os.path.expanduser("~/Library/LaunchAgents")

def get_launch_agent_path() -> str:
    return os.path.join(get_launch_agents_dir(), f"{get_launch_agent_label()}.plist")

def is_launch_agent_loaded() -> bool:
    if sys.platform != "darwin":
        return False
    try:
        domain = get_launchd_domain()
        label = get_launch_agent_label()
        subprocess.run(["launchctl", "print", f"{domain}/{label}"], check=True, capture_output=True, text=True)
        return True
    except Exception:
        return False

def unload_launch_agent() -> None:
    if sys.platform != "darwin":
        return
    try:
        domain = get_launchd_domain()
        label = get_launch_agent_label()
        subprocess.run(["launchctl", "bootout", f"{domain}/{label}"], capture_output=True, text=True)
    except Exception:
        pass

def remove_launch_agent_plist() -> None:
    if sys.platform != "darwin":
        return
    plist_path = get_launch_agent_path()
    try:
        if os.path.exists(plist_path):
            os.remove(plist_path)
    except Exception:
        pass

def create_launch_agent_plist(calendar_interval: Dict[str, int], cwd: str, label: str, log_path: str) -> str:
    python_exe = sys.executable or "python3"
    cli_path = os.path.abspath(sys.argv[0])
    program_arguments = [
        python_exe,
        cli_path,
        "ingest",
        "all",
        "--scheduled",
        "--print"
    ]
    
    plist_args = "\n".join(f"    <string>{escape_plist(arg)}</string>" for arg in program_arguments)
    plist_interval = "\n".join(
        f"    <key>{key}</key>\n    <integer>{value}</integer>"
        for key, value in calendar_interval.items()
    )
    
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>{escape_plist(label)}</string>
  <key>ProgramArguments</key>
  <array>
{plist_args}
  </array>
  <key>WorkingDirectory</key>
  <string>{escape_plist(cwd)}</string>
  <key>StandardOutPath</key>
  <string>{escape_plist(log_path)}</string>
  <key>StandardErrorPath</key>
  <string>{escape_plist(log_path)}</string>
  <key>StartCalendarInterval</key>
  <dict>
{plist_interval}
  </dict>
</dict>
</plist>
"""

def install_launchd_job(cron_expression: str, cwd: str) -> Dict[str, Any]:
    validation = validate_cron_expression(cron_expression)
    if not validation["valid"]:
        raise ValueError(validation["error"])
        
    if sys.platform != "darwin":
        return {
            "launchAgentPath": None,
            "warning": "Schedule saved, but native installation is currently macOS-only."
        }
        
    calendar_interval = parse_launchd_calendar_interval(validation["expression"])
    if not calendar_interval:
        return {
            "launchAgentPath": None,
            "warning": "Schedule saved, but this cron expression is too complex for direct launchd installation."
        }
        
    label = get_launch_agent_label()
    launch_agents_dir = get_launch_agents_dir()
    logs_dir = os.path.expanduser("~/.openwiki/logs")
    plist_path = get_launch_agent_path()
    
    try:
        os.makedirs(launch_agents_dir, exist_ok=True)
        os.makedirs(logs_dir, exist_ok=True)
        
        plist_content = create_launch_agent_plist(
            calendar_interval,
            cwd,
            label,
            os.path.join(logs_dir, "ingestion.schedule.log")
        )
        
        with open(plist_path, "w", encoding="utf-8") as f:
            f.write(plist_content)
        os.chmod(plist_path, 0o600)
    except Exception as e:
        return {
            "launchAgentPath": None,
            "warning": f"Failed to write launch agent plist: {str(e)}"
        }
        
    unload_launch_agent()
    
    try:
        domain = get_launchd_domain()
        subprocess.run(["launchctl", "bootstrap", domain, plist_path], check=True, capture_output=True, text=True)
        return {
            "launchAgentPath": plist_path,
            "warning": None
        }
    except Exception as e:
        return {
            "launchAgentPath": plist_path,
            "warning": f"Failed to load launch agent: {str(e)}"
        }

async def install_connector_schedule(connector_id: str, cron_expression: str, cwd: str) -> Dict[str, Any]:
    validation = validate_cron_expression(cron_expression)
    if not validation["valid"]:
        raise ValueError(validation["error"])
        
    if sys.platform == "darwin":
        res = install_launchd_job(cron_expression, cwd)
        result = {
            "description": validation["description"],
            "expression": validation["expression"],
        }
        if res.get("launchAgentPath"):
            result["launchAgentPath"] = res["launchAgentPath"]
        if res.get("warning"):
            result["warning"] = res["warning"]
        return result
    else:
        warning = install_crontab_job(cron_expression, cwd)
        res = {
            "description": validation["description"],
            "expression": validation["expression"],
        }
        if warning:
            res["warning"] = warning
        return res

async def list_connector_schedules(config: Dict[str, Any]) -> List[Dict[str, Any]]:
    sched = config.get("ingestionSchedule")
    if not sched:
        return []
        
    launch_agent_path = sched.get("launchAgentPath")
    plist_exists = os.path.exists(launch_agent_path) if launch_agent_path else False
    loaded = False if sched.get("pausedAt") else (is_launch_agent_loaded() if sys.platform == "darwin" else True)
    
    return [
        {
            "description": sched.get("description", ""),
            "displayName": "All ingestion",
            "expression": sched.get("expression", ""),
            "launchAgentLoaded": loaded,
            "launchAgentPath": launch_agent_path,
            "launchAgentPlistExists": plist_exists,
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
    
    if sys.platform == "darwin":
        unload_launch_agent()
        warning = None
    else:
        warning = remove_crontab_job()
    next_config["ingestionSchedule"]["warning"] = warning
    
    reconciled = await reconcile_openwiki_power_schedule(next_config)
    
    warnings = []
    if warning:
        warnings.append(warning)
    if reconciled.get("powerSchedule", {}).get("warning"):
        warnings.append(reconciled["powerSchedule"]["warning"])
        
    return {
        "config": reconciled["config"],
        "connectorIds": ["all"],
        "powerSchedule": reconciled.get("powerSchedule"),
        "skippedConnectorIds": [],
        "warnings": warnings,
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
    
    warnings = []
    if result.get("warning"):
        warnings.append(result["warning"])
    if reconciled.get("powerSchedule", {}).get("warning"):
        warnings.append(reconciled["powerSchedule"]["warning"])
        
    return {
        "config": reconciled["config"],
        "connectorIds": ["all"],
        "powerSchedule": reconciled.get("powerSchedule"),
        "skippedConnectorIds": [],
        "warnings": warnings,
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
        
    if sys.platform == "darwin":
        unload_launch_agent()
        remove_launch_agent_plist()
        warning = None
    else:
        warning = remove_crontab_job()
    
    reconciled = await reconcile_openwiki_power_schedule(next_config)
    
    warnings = []
    if warning:
        warnings.append(warning)
    if reconciled.get("powerSchedule", {}).get("warning"):
        warnings.append(reconciled["powerSchedule"]["warning"])
        
    return {
        "config": reconciled["config"],
        "connectorIds": ["all"],
        "powerSchedule": reconciled.get("powerSchedule"),
        "skippedConnectorIds": [],
        "warnings": warnings,
    }

def weekday_number_to_pmset_day(weekday: int) -> str:
    val = 0 if weekday == 7 else weekday
    days = {0: "U", 1: "M", 2: "T", 3: "W", 4: "R", 5: "F", 6: "S"}
    return days.get(val, "")

def parse_pmset_days(weekday: str) -> Optional[str]:
    if weekday == "*":
        return "MTWRFSU"
    val = get_single_cron_number(weekday, 0, 7)
    if val is None:
        return None
    return weekday_number_to_pmset_day(val)

def merge_pmset_days(days_list: List[str]) -> str:
    day_order = "MTWRFSU"
    used_days = set("".join(days_list))
    return "".join(d for d in day_order if d in used_days)

def format_pmset_time(minute_of_day: int) -> str:
    hour = minute_of_day // 60
    minute = minute_of_day % 60
    return f"{hour:02d}:{minute:02d}:00"

def parse_repeat_schedule_time(expression: str) -> Optional[Dict[str, Any]]:
    parts = expression.split()
    if len(parts) < 5 or len(parts) > 6:
        return None
    minute_f, hour_f, day_f, month_f, weekday_f = parts[:5]
    if day_f != "*" or month_f != "*":
        return None
    minute = get_single_cron_number(minute_f, 0, 59)
    hour = get_single_cron_number(hour_f, 0, 23)
    if minute is None or hour is None:
        return None
    days = parse_pmset_days(weekday_f)
    if not days:
        return None
    return {
        "days": days,
        "minuteOfDay": hour * 60 + minute
    }

def get_power_window_for_configured_schedules(config: Dict[str, Any]) -> Optional[Dict[str, str]]:
    parsed_schedules = []
    sched = config.get("ingestionSchedule")
    if sched and not sched.get("pausedAt"):
        parsed = parse_repeat_schedule_time(sched["expression"])
        if parsed:
            parsed_schedules.append(parsed)
            
    if not parsed_schedules:
        return None
        
    days = merge_pmset_days([s["days"] for s in parsed_schedules])
    earliest_minute = min(s["minuteOfDay"] for s in parsed_schedules)
    latest_minute = max(s["minuteOfDay"] for s in parsed_schedules)
    
    wake_minute = earliest_minute - 2
    sleep_minute = latest_minute + 30
    
    if wake_minute < 0 or sleep_minute >= 24 * 60:
        return None
        
    return {
        "days": days,
        "sleepTime": format_pmset_time(sleep_minute),
        "wakeTime": format_pmset_time(wake_minute),
    }

async def install_openwiki_power_schedule(config: Dict[str, Any]) -> Dict[str, Any]:
    power_window = get_power_window_for_configured_schedules(config)
    if not power_window:
        return {
            "days": "MTWRFSU",
            "enabled": False,
            "sleepTime": "",
            "wakeTime": "",
            "warning": "Wake setup skipped because no saved schedules can be represented as a simple macOS repeat wake window.",
        }
        
    if sys.platform != "darwin":
        return {
            "days": power_window["days"],
            "enabled": False,
            "sleepTime": power_window["sleepTime"],
            "wakeTime": power_window["wakeTime"],
            "warning": "Wake setup is currently macOS-only.",
        }
        
    pmset_cmd = f"pmset repeat wakeorpoweron {power_window['days']} {power_window['wakeTime']} sleep {power_window['days']} {power_window['sleepTime']}"
    apple_script = f"do shell script '{pmset_cmd}' with administrator privileges"
    
    try:
        subprocess.run(["osascript", "-e", apple_script], check=True, capture_output=True, text=True)
        return {
            "days": power_window["days"],
            "enabled": True,
            "sleepTime": power_window["sleepTime"],
            "wakeTime": power_window["wakeTime"],
            "warning": "macOS supports one repeat power schedule. OpenWiki updated it to cover the currently saved connector schedules.",
        }
    except Exception as e:
        return {
            "days": power_window["days"],
            "enabled": False,
            "sleepTime": power_window["sleepTime"],
            "wakeTime": power_window["wakeTime"],
            "warning": f"Wake setup was not installed: {str(e)}",
        }

async def cancel_openwiki_power_schedule() -> Dict[str, Any]:
    disabled_schedule = {
        "days": "",
        "enabled": False,
        "sleepTime": "",
        "wakeTime": "",
    }
    if sys.platform != "darwin":
        return {
            **disabled_schedule,
            "warning": "Wake setup is currently macOS-only.",
        }
        
    apple_script = "do shell script 'pmset repeat cancel' with administrator privileges"
    try:
        subprocess.run(["osascript", "-e", apple_script], check=True, capture_output=True, text=True)
        return {
            **disabled_schedule,
            "warning": "OpenWiki removed the macOS repeat wake/sleep schedule.",
        }
    except Exception as e:
        return {
            **disabled_schedule,
            "warning": f"Wake setup was not removed: {str(e)}",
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

