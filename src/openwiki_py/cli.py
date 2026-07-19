import sys
import os
import asyncio
from typing import Any
from openwiki_py.commands import (
    parse_command,
    HelpCommand,
    ErrorCommand,
    RunCommand,
    AuthCommand,
    NgrokCommand,
    CronCommand,
    IngestCommand,
    MigrateCommand,
    should_run_non_interactively,
    get_help_text,
)
from openwiki_py.startup import resolve_startup_command
from openwiki_py.tui.print_mode import run_print_command
from openwiki_py.env import load_openwiki_env
import json

async def run_ingest_command(command: IngestCommand) -> int:
    from openwiki_py.ingestion import run_openwiki_ingestion, parse_ingestion_target
    try:
        target = parse_ingestion_target(command.target or "all")
        if not target:
            raise ValueError(f"Invalid ingestion target: {command.target}")
            
        def on_event(event: Any) -> None:
            if event.get("type") == "text":
                sys.stdout.write(event.get("text", ""))
                sys.stdout.flush()
                
        result = await run_openwiki_ingestion(
            cwd=os.getcwd(),
            options={
                "target": target,
                "modelId": command.modelId,
                "onEvent": on_event,
            }
        )
        sys.stdout.write(f"\nIngestion complete: {len(result['results'])} source(s) processed.\n")
        return 0
    except Exception as e:
        sys.stderr.write(f"{str(e)}\n")
        return 1

async def run_cron_command(command: CronCommand) -> int:
    from openwiki_py.onboarding import read_openwiki_onboarding_config, save_openwiki_onboarding_config
    from openwiki_py.schedules import (
        pause_connector_schedules,
        resume_connector_schedules,
        delete_connector_schedules,
        list_connector_schedules,
        format_schedule_mutation_result,
    )
    try:
        config = await read_openwiki_onboarding_config()
        if command.action != "list":
            if not command.target:
                raise ValueError(f"Target is required for cron {command.action}.")
                
            if command.action == "pause":
                result = await pause_connector_schedules(config, command.target)
            elif command.action == "resume":
                result = await resume_connector_schedules(config, os.getcwd(), command.target)
            else:
                result = await delete_connector_schedules(config, command.target)
                
            await save_openwiki_onboarding_config(result["config"])
            sys.stdout.write(format_schedule_mutation_result(command.action, result))
            
            # Print current cron schedules
            current_schedules = await list_connector_schedules(result["config"])
            sys.stdout.write(f"Active Schedules: {json.dumps(current_schedules, indent=2)}\n")
            return 0
            
        current_schedules = await list_connector_schedules(config)
        sys.stdout.write(f"Active Schedules: {json.dumps(current_schedules, indent=2)}\n")
        return 0
    except Exception as e:
        sys.stderr.write(f"{str(e)}\n")
        return 1

async def run_ngrok_command(command: NgrokCommand) -> int:
    from openwiki_py.auth.ngrok import start_ngrok_tunnel
    try:
        await start_ngrok_tunnel(port=command.port, url=command.url)
        return 0
    except Exception as e:
        sys.stderr.write(f"{str(e)}\n")
        return 1

async def run_auth_command(command: AuthCommand) -> int:
    from openwiki_py.auth.oauth import format_auth_provider_list, run_oauth_auth
    from openwiki_py.auth.configure import (
        configure_auth_provider,
        list_auth_provider_tools,
        should_discover_tools_after_auth,
    )
    try:
        if command.action == "list":
            sys.stdout.write(f"{format_auth_provider_list()}\n")
        else:
            if command.provider is None:
                raise ValueError("Auth provider is required.")
                
            if command.action == "configure":
                result = configure_auth_provider(command.provider, {"force": command.force})
                status_str = "Config already exists" if result["status"] == "exists" else f"Config {result['status']}"
                sys.stdout.write(f"{status_str}: {result['configPath']}\n")
                for step in result["nextSteps"]:
                    sys.stdout.write(f"- {step}\n")
            elif command.action == "tools":
                result = list_auth_provider_tools(command.provider)
                sys.stdout.write(f"Tools for {result['provider']} ({result['configPath']})\n")
                sys.stdout.write(f"Wrote discovery: {result['rawFile']}\n")
                sys.stdout.write(f"{json.dumps(result['tools'], indent=2)}\n")
            else:
                result = await run_oauth_auth(command.provider)
                sys.stdout.write(f"Saved {result['provider']} auth values: {', '.join(result['savedEnvKeys'])}\n")
                
                configure_result = configure_auth_provider(command.provider, {"force": command.force})
                status_str = "Config already exists" if configure_result["status"] == "exists" else f"Config {configure_result['status']}"
                sys.stdout.write(f"{status_str}: {configure_result['configPath']}\n")
                for step in configure_result["nextSteps"]:
                    sys.stdout.write(f"- {step}\n")
                    
                if should_discover_tools_after_auth(command.provider):
                    try:
                        tools_result = list_auth_provider_tools(command.provider)
                        sys.stdout.write(f"Discovered {len(tools_result['tools'])} MCP tool(s); wrote {tools_result['rawFile']}\n")
                        tool_names = [t["name"] for t in tools_result["tools"]][:20]
                        if tool_names:
                            sys.stdout.write(f"Tools: {', '.join(tool_names)}\n")
                    except Exception as e:
                        sys.stdout.write(f"MCP tool discovery skipped: {str(e)}\n")
        return 0
    except Exception as e:
        sys.stderr.write(f"{str(e)}\n")
        return 1

async def run_migrate_command(command: MigrateCommand) -> int:
    import sys
    if command.dryRun:
        sys.stdout.write("Dry run: migrate command parsed successfully. Migration would run the migrate-wiki-to-okf workflow.\n")
        sys.stdout.flush()
        return 0

    from openwiki_py.agent.runtime import run_openwiki_agent, create_openwiki_thread_id
    from openwiki_py.agent.types import OpenWikiRunOptions, OpenWikiOutputMode
    import os

    try:
        user_message = "Make the existing OpenWiki fully OKF-compliant by running the migrate-wiki-to-okf workflow."
        runtime_cwd = os.getcwd()
        runtime_output_mode: OpenWikiOutputMode = "repository"
        
        output = []
        options = OpenWikiRunOptions(
            debug=False,
            isFollowup=False,
            modelId=command.modelId,
            outputMode=runtime_output_mode,
            threadId=create_openwiki_thread_id(runtime_cwd),
            userMessage=user_message,
            onEvent=lambda event: output.append(event.text) if (event.type == "text" and getattr(event, "source", "main") != "subgraph") else None
        )
        
        await run_openwiki_agent(
            "update",
            cwd=runtime_cwd,
            options=options,
        )
        
        text = "".join(output).strip()
        if len(text) > 0:
            sys.stdout.write(f"{text}\n")
            sys.stdout.flush()
        return 0
    except Exception as error:
        sys.stderr.write(f"{str(error)}\n")
        sys.stderr.flush()
        return 1

async def async_main(argv: list[str]) -> int:
    parsed_command = parse_command(argv)

    if isinstance(parsed_command, HelpCommand):
        sys.stdout.write(get_help_text())
        sys.stdout.write("\n")
        return 0

    if isinstance(parsed_command, ErrorCommand):
        sys.stderr.write(f"{parsed_command.message}\n")
        return parsed_command.exitCode

    if parsed_command.kind in ("run", "auth", "cron", "ingest", "ngrok", "migrate"):
        await load_openwiki_env()

    command = await resolve_startup_command(parsed_command, cwd=os.getcwd())

    if isinstance(command, ErrorCommand):
        sys.stderr.write(f"{command.message}\n")
        return command.exitCode

    if isinstance(command, AuthCommand):
        return await run_auth_command(command)

    if isinstance(command, NgrokCommand):
        return await run_ngrok_command(command)

    if isinstance(command, CronCommand):
        return await run_cron_command(command)

    if isinstance(command, IngestCommand):
        return await run_ingest_command(command)

    if isinstance(command, MigrateCommand):
        return await run_migrate_command(command)

    if isinstance(command, RunCommand):
        is_stdin_tty = sys.stdin.isatty()
        if should_run_non_interactively(command, is_stdin_tty):
            return await run_print_command(command)
        else:
            from openwiki_py.tui.app import OpenWikiApp
            app = OpenWikiApp(command)
            await app.run_async()
            return 0

    sys.stderr.write(f"Command kind {command.kind} is not supported in the current milestone.\n")
    return 1

def main() -> None:
    try:
        exit_code = asyncio.run(async_main(sys.argv))
        sys.exit(exit_code)
    except SystemExit:
        raise
    except Exception as e:
        sys.stderr.write(f"Unhandled error: {str(e)}\n")
        sys.exit(1)
