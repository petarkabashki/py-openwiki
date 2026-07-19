import os
import re
from dataclasses import dataclass
from typing import Any, List, Literal, Optional, Dict, Union, cast
from openwiki_py.constants import isValidModelId, normalizeModelId

class CliCommand:
    kind: str
    exitCode: int

@dataclass
class AuthCommand(CliCommand):
    action: Literal["configure", "list", "oauth", "tools"]
    provider: Optional[str]
    force: bool = False
    kind: str = "auth"
    exitCode: int = 0

@dataclass
class NgrokCommand(CliCommand):
    action: Literal["start"]
    port: int
    url: Optional[str]
    kind: str = "ngrok"
    exitCode: int = 0

@dataclass
class IngestCommand(CliCommand):
    target: Any  # Union[str, Dict[str, str]]
    modelId: Optional[str] = None
    print: bool = False
    scheduledOnly: bool = False
    kind: str = "ingest"
    exitCode: int = 0

@dataclass
class CronCommand(CliCommand):
    action: Literal["delete", "list", "pause", "resume"]
    target: Optional[str] = None
    kind: str = "cron"
    exitCode: int = 0

@dataclass
class HelpCommand(CliCommand):
    kind: str = "help"
    exitCode: int = 0

@dataclass
class MigrateCommand(CliCommand):
    dryRun: bool = False
    modelId: Optional[str] = None
    kind: str = "migrate"
    exitCode: int = 0

@dataclass
class RunCommand(CliCommand):
    command: Literal["chat", "init", "update"]
    dryRun: bool
    mode: Literal["personal", "code"]
    modeSource: Literal["default", "option", "positional"]
    modelId: Optional[str]
    print: bool
    shouldStart: bool
    userMessage: Optional[str]
    telemetryFile: Optional[str]
    kind: str = "run"
    exitCode: int = 0

@dataclass
class ErrorCommand(CliCommand):
    message: str
    kind: str = "error"
    exitCode: int = 1

HelpRow = Dict[str, str]

help_content: Dict[str, Any] = {
    "title": "OpenWiki",
    "description": "Run an agent that generates and maintains a project or local knowledge wiki.",
    "usage": [
        "openwiki [--init|--update] [message]",
        "openwiki code [--init|--update] [message]",
        "openwiki personal [--init|--update] [message]",
        "openwiki --mode <personal|code> [--init|--update] [message]",
        "openwiki [--modelId <model>]",
        "openwiki [--modelId <model>] [message]",
        "openwiki --update [message]",
        "openwiki auth <provider>",
        "openwiki auth configure <provider> [--force]",
        "openwiki auth tools <provider>",
        "openwiki ingest <source|source-instance|all>",
        "openwiki cron list",
        "openwiki cron pause <source|all>",
        "openwiki cron resume <source|all>",
        "openwiki cron delete <source|all>",
        "openwiki ngrok start [url] [--port <port>]",
        "openwiki migrate [--dry-run] [--modelId <model>]",
    ],
    "commands": [
        {
            "label": "openwiki code",
            "description": "Run OpenWiki for the current repository, writing docs under repo openwiki/ and using GitHub Actions for recurrence.",
        },
        {
            "label": "openwiki personal",
            "description": "Run OpenWiki as your local personal brain over configured sources, writing to ~/.openwiki/wiki.",
        },
        {
            "label": "openwiki",
            "description": "Open the interactive OpenWiki code chat for the current repository.",
        },
        {
            "label": "openwiki auth <provider>",
            "description": "Authenticate, create connector config, and discover MCP tools when available.",
        },
        {
            "label": "openwiki auth configure <provider>",
            "description": "Create local connector config that references saved auth env vars.",
        },
        {
            "label": "openwiki auth tools <provider>",
            "description": "List available MCP tools for a configured auth provider.",
        },
        {
            "label": "openwiki ingest <source|source-instance|all>",
            "description": "Run ingestion and wiki update runs for one connector, one source instance, or all configured sources.",
        },
        {
            "label": "openwiki cron list",
            "description": "List saved connector schedules and local launchd status.",
        },
        {
            "label": "openwiki cron pause <source|all>",
            "description": "Pause saved connector schedules and reconcile the Mac wake window.",
        },
        {
            "label": "openwiki cron resume <source|all>",
            "description": "Resume paused connector schedules and reconcile the Mac wake window.",
        },
        {
            "label": "openwiki cron delete <source|all>",
            "description": "Delete saved connector schedules and remove stale local schedule files.",
        },
        {
            "label": "openwiki ngrok start [url]",
            "description": "Start an ngrok tunnel for Slack OAuth, optionally using a fixed HTTPS URL.",
        },
        {
            "label": "openwiki migrate [--dry-run] [--modelId <model>]",
            "description": "Run the migrate-wiki-to-okf workflow to format and clean the wiki docs to conform to the OpenWiki Knowledge Format (OKF).",
        },
    ],
    "options": [
        {
            "label": "--init",
            "description": "Generate initial OpenWiki documentation. Defaults to code mode; use personal to initialize the local personal brain.",
        },
        {
            "label": "--update",
            "description": "Update existing OpenWiki documentation. Defaults to code mode; use personal to update the local personal brain.",
        },
        {
            "label": "--mode <personal|code>",
            "description": "Choose the personal brain (local, over configured sources) or the code brain (repository docs).",
        },
        {
            "label": "-p, --print",
            "description": "Run once and print the final assistant output.",
        },
        {
            "label": "--debug",
            "description": "Show full credential and error diagnostics when a run fails.",
        },
        {
            "label": "--modelId <id>",
            "description": "Use a model ID for this run.",
        },
        {
            "label": "--telemetry-file <path>",
            "description": "Write the exact anonymous telemetry payload to a local JSON file.",
        },
    ],
    "developmentOptions": [
        {
            "label": "--dry-run",
            "description": "Show what would run without invoking the agent.",
        },
    ],
    "examples": [
        "openwiki",
        "openwiki --init",
        "openwiki personal --init",
        "openwiki code --init",
        "openwiki --update",
        "openwiki --update --mode personal",
        'openwiki "What can you do?"',
        'openwiki -p "Summarize what OpenWiki can do"',
        "openwiki --modelId gpt-5.5",
        'openwiki --update --modelId gpt-5.5 "Please document the API routes first"',
        'openwiki personal --update "Refresh the wiki from configured connectors"',
        "openwiki ingest all",
        "openwiki ingest web-search",
        "openwiki ingest web-search-2",
        "openwiki cron list",
        "openwiki cron pause web-search",
        "openwiki cron resume web-search",
        "openwiki cron delete web-search",
        "openwiki auth slack",
        "openwiki auth gmail",
        "openwiki auth notion",
        "openwiki auth tools notion",
        "openwiki ngrok start",
        "openwiki ngrok start https://openwiki.ngrok.app",
    ],
    "developmentExamples": ["openwiki --dry-run"],
}

def is_auth_provider_id(value: str) -> bool:
    return value in ("gmail", "notion", "slack", "x")

def is_known_connector_id(value: str) -> bool:
    return value in ("git-repo", "google", "hackernews", "notion", "slack", "web-search", "x")

def is_safe_source_instance_id(value: str) -> bool:
    return bool(re.match(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,119}$", value))

def parse_ingestion_target(value: str) -> Any:
    if value == "all":
        return "all"
    if is_known_connector_id(value):
        return value
    if is_safe_source_instance_id(value):
        return {"kind": "source-instance", "id": value}
    return None

def resolve_explicit_mode(
    current_mode: Literal["personal", "code"],
    mode_source: Literal["default", "option", "positional"],
    next_mode: Literal["personal", "code"],
) -> Union[Dict[str, Any], ErrorCommand]:
    if current_mode == next_mode or mode_source == "default":
        return {"kind": "ok", "mode": next_mode}
    return ErrorCommand(message=f"Conflicting modes: {current_mode} and {next_mode}.")

def is_openwiki_run_mode(value: str) -> bool:
    return value in ("personal", "code")

def parse_command(argv: List[str]) -> CliCommand:
    if argv:
        base_name = os.path.basename(argv[0])
        if base_name in ("openwiki", "openwiki-py", "__main__.py") or "pytest" in base_name:
            argv = argv[1:]

    if not argv:
        return parse_run_command([], "code", "default")

    if argv[0] in ("--help", "-h"):
        return HelpCommand()

    if argv[0] == "auth":
        action: Literal["configure", "tools", "oauth"] = "oauth"
        if len(argv) > 1:
            if argv[1] == "configure":
                action = "configure"
            elif argv[1] == "tools":
                action = "tools"
                
        provider = None
        if action in ("configure", "tools"):
            if len(argv) > 2:
                provider = argv[2]
        else:
            if len(argv) > 1:
                provider = argv[1]
            else:
                provider = "list"

        option_args = argv[3:] if action in ("configure", "tools") else argv[2:]
        unknown_option = next((arg for arg in option_args if arg != "--force"), None)
        force = "--force" in option_args

        if unknown_option:
            return ErrorCommand(message=f"Unknown option for auth: {unknown_option}")

        if provider == "list" and action == "oauth":
            return AuthCommand(action="list", provider=None, force=False)

        if not provider or not is_auth_provider_id(provider):
            if action == "configure":
                msg = "Usage: openwiki auth configure <provider> [--force]"
            elif action == "tools":
                msg = "Usage: openwiki auth tools <provider>"
            else:
                msg = f"Unknown auth provider: {provider}"
            return ErrorCommand(message=msg)

        return AuthCommand(action=action, provider=provider, force=force)

    if argv[0] == "ngrok":
        if len(argv) < 2 or argv[1] != "start":
            return ErrorCommand(message="Usage: openwiki ngrok start [url] [--port <port>]")

        port = 53682
        url = None
        option_args = argv[2:]
        index = 0
        while index < len(option_args):
            arg = option_args[index]
            if arg == "--port":
                if index + 1 >= len(option_args):
                    return ErrorCommand(message="--port requires a value.")
                raw_port = option_args[index + 1]
                try:
                    port = int(raw_port)
                except ValueError:
                    return ErrorCommand(message="--port must be between 1024 and 65535.")
                index += 2
                continue
            if arg.startswith("--port="):
                raw_port = arg[len("--port="):]
                try:
                    port = int(raw_port)
                except ValueError:
                    return ErrorCommand(message="--port must be between 1024 and 65535.")
                index += 1
                continue
            if not arg.startswith("-") and url is None:
                url = arg
                index += 1
                continue
            return ErrorCommand(message=f"Unknown option for ngrok: {arg}")

        if port < 1024 or port > 65535:
            return ErrorCommand(message="--port must be between 1024 and 65535.")

        return NgrokCommand(action="start", port=port, url=url)

    if argv[0] == "ingest":
        target = parse_ingestion_target(argv[1] if len(argv) > 1 else "all")
        if not target:
            return ErrorCommand(
                message="Usage: openwiki ingest <source|source-instance|all> [--print] [--modelId <id>]"
            )

        model_id = None
        print_flag = False
        scheduled_only = False
        option_args = argv[2:]
        index = 0
        while index < len(option_args):
            arg = option_args[index]
            if arg in ("--print", "-p"):
                print_flag = True
                index += 1
                continue
            if arg == "--scheduled":
                scheduled_only = True
                index += 1
                continue
            if arg in ("--modelId", "--model-id"):
                if index + 1 >= len(option_args):
                    return ErrorCommand(message=f"{arg} requires a model ID.")
                raw_model_id = option_args[index + 1]
                if raw_model_id.startswith("-"):
                    return ErrorCommand(message=f"{arg} requires a model ID.")
                parsed_model_id = normalizeModelId(raw_model_id)
                if not isValidModelId(parsed_model_id):
                    return ErrorCommand(message=f"Invalid model ID: {raw_model_id}")
                model_id = parsed_model_id
                index += 2
                continue
            if arg.startswith("--modelId=") or arg.startswith("--model-id="):
                raw_model_id = arg.split("=", 1)[1] if "=" in arg else ""
                parsed_model_id = normalizeModelId(raw_model_id)
                if not isValidModelId(parsed_model_id):
                    return ErrorCommand(message=f"Invalid model ID: {raw_model_id}")
                model_id = parsed_model_id
                index += 1
                continue
            return ErrorCommand(message=f"Unknown option for ingest: {arg}")

        return IngestCommand(
            target=target,
            modelId=model_id,
            print=print_flag,
            scheduledOnly=scheduled_only,
        )

    if argv[0] == "cron":
        if len(argv) == 2 and argv[1] == "list":
            return CronCommand(action="list", target=None)
        if len(argv) >= 2 and argv[1] in ("pause", "resume", "delete"):
            target_str = argv[2] if len(argv) > 2 else ""
            target = parse_ingestion_target(target_str)
            if not target or not isinstance(target, str) or len(argv) > 3:
                return ErrorCommand(message=f"Usage: openwiki cron {argv[1]} <source|all>")
            return CronCommand(action=cast(Literal["delete", "list", "pause", "resume"], argv[1]), target=target)
        return ErrorCommand(
            message="Usage: openwiki cron list | pause <source|all> | resume <source|all> | delete <source|all>"
        )

    if argv[0] == "migrate":
        dry_run = False
        model_id = None
        option_args = argv[1:]
        index = 0
        while index < len(option_args):
            arg = option_args[index]
            if arg in ("--dry-run", "-d"):
                dry_run = True
                index += 1
                continue
            if arg in ("--modelId", "--model-id"):
                if index + 1 >= len(option_args):
                    return ErrorCommand(message=f"{arg} requires a model ID.")
                raw_model_id = option_args[index + 1]
                if raw_model_id.startswith("-"):
                    return ErrorCommand(message=f"{arg} requires a model ID.")
                parsed_model_id = normalizeModelId(raw_model_id)
                if not isValidModelId(parsed_model_id):
                    return ErrorCommand(message=f"Invalid model ID: {raw_model_id}")
                model_id = parsed_model_id
                index += 2
                continue
            return ErrorCommand(message=f"Unknown option for migrate: {arg}")
        return MigrateCommand(dryRun=dry_run, modelId=model_id)

    if is_openwiki_run_mode(argv[0]):
        return parse_run_command(argv[1:], cast(Literal["personal", "code"], argv[0]), "positional")

    return parse_run_command(argv, "code", "default")

def parse_run_command(
    argv: List[str],
    initial_mode: Literal["personal", "code"],
    initial_mode_source: Literal["default", "option", "positional"],
) -> CliCommand:
    dry_run = False
    mode = initial_mode
    mode_source = initial_mode_source
    model_id = None
    print_flag = False
    command: Literal["chat", "init", "update"] = "chat"
    telemetry_file = None
    user_message_parts: List[str] = []

    index = 0
    while index < len(argv):
        arg = argv[index]
        if arg in ("--help", "-h"):
            return HelpCommand()
        if arg == "--dry-run":
            if not is_development_mode():
                return ErrorCommand(message=f"Unknown option: {arg}")
            dry_run = True
            index += 1
            continue
        if arg in ("--print", "-p"):
            print_flag = True
            index += 1
            continue
        if arg == "--debug":
            os.environ["OPENWIKI_DEBUG"] = "1"
            index += 1
            continue
        if arg in ("--init", "--update"):
            next_command: Literal["init", "update"] = "init" if arg == "--init" else "update"
            if command != "chat" and command != next_command:
                return ErrorCommand(message="--init and --update cannot be used together.")
            command = next_command
            index += 1
            continue
        if arg == "--mode":
            if index + 1 >= len(argv):
                return ErrorCommand(message="--mode requires personal or code.")
            next_arg = argv[index + 1]
            if next_arg.startswith("-"):
                return ErrorCommand(message="--mode requires personal or code.")
            if not is_openwiki_run_mode(next_arg):
                return ErrorCommand(message=f"Invalid mode: {next_arg}. Expected personal or code.")
            mode_res = resolve_explicit_mode(mode, mode_source, cast(Literal["personal", "code"], next_arg))
            if isinstance(mode_res, ErrorCommand):
                return mode_res
            mode = mode_res["mode"]
            mode_source = "option"
            index += 2
            continue
        if arg.startswith("--mode="):
            raw_mode = arg.split("=", 1)[1] if "=" in arg else ""
            if not is_openwiki_run_mode(raw_mode):
                return ErrorCommand(message=f"Invalid mode: {raw_mode}. Expected personal or code.")
            mode_res = resolve_explicit_mode(mode, mode_source, cast(Literal["personal", "code"], raw_mode))
            if isinstance(mode_res, ErrorCommand):
                return mode_res
            mode = mode_res["mode"]
            mode_source = "option"
            index += 1
            continue
        if arg in ("--modelId", "--model-id"):
            if index + 1 >= len(argv):
                return ErrorCommand(message=f"{arg} requires a model ID.")
            next_arg = argv[index + 1]
            if next_arg.startswith("-"):
                return ErrorCommand(message=f"{arg} requires a model ID.")
            parsed_model_id = normalizeModelId(next_arg)
            if not isValidModelId(parsed_model_id):
                return ErrorCommand(message=f"Invalid model ID: {next_arg}")
            model_id = parsed_model_id
            index += 2
            continue
        if arg.startswith("--modelId=") or arg.startswith("--model-id="):
            raw_model_id = arg.split("=", 1)[1] if "=" in arg else ""
            parsed_model_id = normalizeModelId(raw_model_id)
            if not isValidModelId(parsed_model_id):
                return ErrorCommand(message=f"Invalid model ID: {raw_model_id}")
            model_id = parsed_model_id
            index += 1
            continue
        if arg == "--telemetry-file":
            if index + 1 >= len(argv):
                return ErrorCommand(message="--telemetry-file requires a path.")
            next_arg = argv[index + 1]
            if next_arg.startswith("-"):
                return ErrorCommand(message="--telemetry-file requires a path.")
            telemetry_file = next_arg
            index += 2
            continue
        if arg.startswith("--telemetry-file="):
            value = arg.split("=", 1)[1] if "=" in arg else ""
            if len(value) == 0:
                return ErrorCommand(message="--telemetry-file requires a path.")
            telemetry_file = value
            index += 1
            continue
        if arg.startswith("-"):
            return ErrorCommand(message=f"Unknown option: {arg}")

        if is_openwiki_run_mode(arg) and mode_source == "default" and len(user_message_parts) == 0:
            mode = cast(Literal["personal", "code"], arg)
            mode_source = "positional"
            index += 1
            continue

        user_message_parts.append(arg)
        index += 1

    user_message = " ".join(user_message_parts) if user_message_parts else None
    should_start = command != "chat" or user_message is not None

    if command != "chat" and mode_source == "default":
        mode = "code"

    if print_flag and not should_start:
        return ErrorCommand(message="-p, --print requires a message, --init, or --update.")

    return RunCommand(
        command=command,
        dryRun=dry_run,
        mode=mode,
        modeSource=mode_source,
        modelId=model_id,
        print=print_flag,
        shouldStart=should_start,
        userMessage=user_message,
        telemetryFile=telemetry_file,
    )

def should_run_non_interactively(command: CliCommand, stdin_is_tty: bool) -> bool:
    if not isinstance(command, RunCommand):
        return False
    return (
        not command.dryRun and (command.print or (not stdin_is_tty and command.shouldStart))
    )

def is_development_mode() -> bool:
    return (
        os.environ.get("NODE_ENV") == "development" or os.environ.get("OPENWIKI_DEV") == "1"
    )

def command_emits_telemetry(command: CliCommand) -> bool:
    if not isinstance(command, RunCommand):
        return False
    return (
        not command.dryRun and command.command in ("init", "update")
    )

def get_help_text() -> str:
    help_sections: List[str] = [
        help_content["title"],
        f"  {help_content['description']}",
        "",
        "Usage",
        *[f"  {line}" for line in help_content["usage"]],
        "",
        "Commands",
        *format_rows(help_content["commands"]),
        "",
        "Options",
        *format_rows(help_content["options"]),
        "",
    ]
    if is_development_mode():
        help_sections.extend([
            "Development Options",
            *format_rows(help_content["developmentOptions"]),
            "",
        ])
    help_sections.extend([
        "Examples",
        *[f"  {line}" for line in help_content["examples"]],
    ])
    if is_development_mode():
        help_sections.extend([
            *[f"  {line}" for line in help_content["developmentExamples"]],
        ])
    return "\n".join(help_sections)

def format_rows(rows: List[Dict[str, str]]) -> List[str]:
    if not rows:
        return []
    label_width = max(len(row["label"]) for row in rows)
    return [f"  {row['label'].ljust(label_width)}  {row['description']}" for row in rows]
