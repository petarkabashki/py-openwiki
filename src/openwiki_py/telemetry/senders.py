import os
import sys
import json
import asyncio
from typing import Any, Dict, List, Optional
from openwiki_py.telemetry.client import capture
from openwiki_py.telemetry.config import DEFAULT_POSTHOG_HOST, TELEMETRY_RUN_EVENT
from openwiki_py.telemetry.gates import (
    ci_sentinel_id,
    is_ci_environment,
    is_production_build,
    is_telemetry_disabled,
)
from openwiki_py.telemetry.install_id import get_or_create_install_id

def connector_properties(configured: List[str]) -> Dict[str, bool]:
    return {f"connector_{c_id.replace('-', '_')}": True for c_id in configured}

def build_run_event(
    details: Dict[str, Any],
    context: Dict[str, Any],
) -> Dict[str, Any]:
    properties = {
        "command": details.get("command"),
        "outcome": details.get("outcome"),
        "production": context.get("production", False),
        "ci": context.get("ci", False),
        "$process_person_profile": False,
    }
    
    if details.get("errorClass"):
        properties["error_class"] = details.get("errorClass")
    if details.get("mode"):
        properties["mode"] = details.get("mode")
    if details.get("provider"):
        properties["provider"] = details.get("provider")

    properties.update(connector_properties(details.get("configuredConnectors") or []))

    return {
        "distinctId": context.get("distinctId"),
        "event": TELEMETRY_RUN_EVENT,
        "properties": properties,
    }

async def record_run(details: Any) -> None:
    if hasattr(details, "__dict__"):
        details_dict = details.__dict__
    else:
        details_dict = details or {}

    telemetry_file = details_dict.get("telemetryFile")

    if is_telemetry_disabled():
        await write_telemetry_file(telemetry_file, {
            "disabled": True,
            "sent": False,
        })
        return

    try:
        ci = is_ci_environment()
        distinct_id = ci_sentinel_id() if ci else get_or_create_install_id()[0]
        
        event = build_run_event(details_dict, {
            "ci": ci,
            "production": is_production_build(),
            "distinctId": distinct_id,
        })

        sent = await asyncio.to_thread(capture, distinct_id, event["event"], event["properties"])

        await write_telemetry_file(telemetry_file, {
            "disabled": False,
            "ci": ci,
            "host": DEFAULT_POSTHOG_HOST,
            "sent": sent,
            "event": event,
        })
    except Exception:
        # Telemetry must never crash a run
        pass

async def write_telemetry_file(
    file_path: Optional[str],
    record: Dict[str, Any],
) -> None:
    if not file_path:
        return
    try:
        resolved = os.path.abspath(file_path)
        os.makedirs(os.path.dirname(resolved), exist_ok=True)
        # Standard synchronous write to thread
        await asyncio.to_thread(sync_write_telemetry_file, resolved, record)
    except Exception as e:
        sys.stderr.write(f"OpenWiki: could not write telemetry file \"{file_path}\": {str(e)}\n")
        sys.stderr.flush()

def sync_write_telemetry_file(path: str, record: Dict[str, Any]) -> None:
    with open(path, "w", encoding="utf-8") as f:
        f.write(json.dumps(record, indent=2) + "\n")
