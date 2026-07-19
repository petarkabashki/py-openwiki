from typing import Any, Dict
from openwiki_py.agent.types import OpenWikiCommand, OpenWikiRunOptions
from openwiki_py.connectors.registry import get_configured_connector_ids
from openwiki_py.telemetry.senders import record_run

async def record_run_safe(
    command: OpenWikiCommand,
    options: OpenWikiRunOptions,
    facts: Dict[str, Any],
) -> None:
    if command not in ("init", "update"):
        return

    output_mode = options.outputMode or "local-wiki"

    details = {
        "command": command,
        "outcome": facts.get("outcome"),
        "errorClass": facts.get("errorClass"),
        "telemetryFile": options.telemetryFile,
    }

    if command == "init":
        details["mode"] = "code" if output_mode == "repository" else "personal"
        details["provider"] = facts.get("provider") or "unknown"
        details["configuredConnectors"] = get_configured_connector_ids()

    await record_run(details)
