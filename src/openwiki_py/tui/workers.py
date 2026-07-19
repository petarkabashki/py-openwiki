from typing import Any
from openwiki_py.agent.runtime import run_openwiki_agent
from openwiki_py.agent.types import OpenWikiRunOptions, OpenWikiCommand

async def run_agent_in_worker(
    command_name: OpenWikiCommand,
    cwd: str,
    options: OpenWikiRunOptions,
) -> Any:
    """Helper to run the OpenWiki agent runner asynchronously within a Textual background task."""
    return await run_openwiki_agent(command_name, cwd, options)
