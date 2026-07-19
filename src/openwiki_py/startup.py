import sys
import os
from typing import Optional
from openwiki_py.commands import CliCommand, RunCommand, ErrorCommand
from openwiki_py.constants import (
    resolveConfiguredProvider,
    getMissingProviderEnvKey,
    getProviderCredentialHint,
)
from openwiki_py.agent.utils import (
    should_check_update_noop,
    get_update_noop_status,
)

async def resolve_startup_command(
    command: CliCommand,
    cwd: Optional[str] = None,
    is_stdin_tty: Optional[bool] = None,
) -> CliCommand:
    stdin_tty = is_stdin_tty if is_stdin_tty is not None else sys.stdin.isatty()

    if isinstance(command, RunCommand):
        if not command.dryRun and not command.shouldStart and not stdin_tty:
            return ErrorCommand(
                message="Interactive chat requires a terminal. Pass a message or use --init or --update for non-interactive runs."
            )

        if not command.dryRun and command.shouldStart and (command.print or not stdin_tty):
            provider = resolveConfiguredProvider()
            missing_env_key = getMissingProviderEnvKey(provider)

            if missing_env_key:
                if command.print and await can_skip_clean_update_before_credentials(
                    command,
                    cwd or os.getcwd(),
                ):
                    return command

                hint = getProviderCredentialHint(provider)
                hint_str = f" {hint}" if hint else ""
                return ErrorCommand(
                    message=f"{missing_env_key} is required for non-interactive runs. Run openwiki in an interactive terminal to save credentials.{hint_str}"
                )

        if not command.dryRun and command.userMessage is not None and len(command.userMessage.strip()) == 0:
            return ErrorCommand(
                message="User message cannot be empty."
            )

    return command

async def can_skip_clean_update_before_credentials(
    command: RunCommand,
    cwd: str,
) -> bool:
    if (
        command.command != "update"
        or command.userMessage is not None
        or not should_check_update_noop({"userMessage": command.userMessage})
    ):
        return False

    try:
        noop_status = await get_update_noop_status(cwd)
        return noop_status.shouldSkip
    except Exception:
        return False
