import sys
from typing import List
from openwiki_py.agent.runtime import run_openwiki_agent, create_openwiki_thread_id
from openwiki_py.agent.types import OpenWikiRunOptions
from openwiki_py.commands import RunCommand
from openwiki_py.openwiki_home import (
    openwiki_local_wiki_dir,
)

async def run_print_command(command: RunCommand) -> int:
    try:
        output: List[str] = []

        # TS:
        # const runtimeCwd = getRunModeCwd(command.mode);
        # const runtimeOutputMode = getRunModeOutputMode(command.mode);
        # Let's map command.mode: "personal" or "code"
        from openwiki_py.agent.types import OpenWikiOutputMode
        runtime_output_mode: OpenWikiOutputMode
        if command.mode == "code":
            # For code mode, the runtime cwd is the current working directory, and output mode is "repository"
            import os
            runtime_cwd = os.getcwd()
            runtime_output_mode = "repository"
        else:
            # For personal mode, the runtime cwd is openwiki_local_wiki_dir (~/.openwiki/wiki), and output mode is "local-wiki"
            runtime_cwd = str(openwiki_local_wiki_dir)
            runtime_output_mode = "local-wiki"

        # Note: Code mode setup is handled by startup / command parsing or in subsequent PRs.
        # We can implement a basic ensureCodeModeRepoSetup if needed, but the TS implementation runs it.

        options = OpenWikiRunOptions(
            debug=False,  # Can check sys.argv for --debug or similar
            isFollowup=(command.command == "chat"),
            modelId=command.modelId,
            outputMode=runtime_output_mode,
            threadId=create_openwiki_thread_id(runtime_cwd),
            userMessage=command.userMessage,
            telemetryFile=command.telemetryFile,
            onEvent=lambda event: output.append(event.text) if (event.type == "text" and getattr(event, "source", "main") != "subgraph") else None
        )

        # In python, print commands might have debug set via openwiki_py command line options or dry run checks.
        # Let's run the agent:
        await run_openwiki_agent(
            command.command,
            cwd=runtime_cwd,
            options=options,
        )

        text = "".join(output).strip()
        if len(text) > 0:
            sys.stdout.write(f"{text}\n")
            sys.stdout.flush()
        return 0

    except Exception as error:
        # Print error to stderr
        sys.stderr.write(f"{str(error)}\n")
        sys.stderr.flush()
        return 1
