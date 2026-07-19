import os
import hashlib
import json
import datetime
import asyncio
from typing import Any, Dict, List, Optional
from openwiki_py.constants import OPEN_WIKI_DIR, UPDATE_METADATA_PATH
from openwiki_py.fs_errors import (
    is_expected_snapshot_race_error,
    is_file_not_found_error,
)
from openwiki_py.onboarding import (
    read_openwiki_onboarding_config,
    read_repository_wiki_instructions,
)
from openwiki_py.agent.types import (
    OpenWikiCommand,
    OpenWikiOutputMode,
    UpdateMetadata,
    RunContext,
)

LOCAL_WIKI_METADATA_PATH = ".last-update.json"

class UpdateNoopStatus:
    def __init__(self, should_skip: bool, git_head: Optional[str] = None, model: Optional[str] = None, reason: Optional[str] = None):
        self.shouldSkip = should_skip  # camelCase to match TS
        self.gitHead = git_head
        self.model = model
        self.reason = reason

def should_check_update_noop(options: Dict[str, Any]) -> bool:
    msg = options.get("userMessage")
    return not (msg and msg.strip())

async def get_update_noop_status(cwd: str) -> UpdateNoopStatus:
    last_update = await read_last_update(cwd, "repository")
    if not last_update or not last_update.gitHead:
        return UpdateNoopStatus(should_skip=False, reason="missing previous update git head")

    head = await get_git_head(cwd)
    if not head:
        return UpdateNoopStatus(should_skip=False, reason="missing current git head")

    status = await run_git(cwd, ["status", "--short", "--untracked-files=all"])
    meaningful_status = [
        line.strip()
        for line in status.split("\n")
        if line.strip() and not is_update_metadata_status_line(line)
    ]

    if len(meaningful_status) > 0:
        return UpdateNoopStatus(should_skip=False, reason="worktree has changes")

    if head != last_update.gitHead:
        committed_paths = await get_changed_paths_since_last_update(cwd, last_update.gitHead)
        if len(committed_paths) == 0 or any(not is_openwiki_path(p) for p in committed_paths):
            return UpdateNoopStatus(should_skip=False, reason="git head changed")

    return UpdateNoopStatus(should_skip=True, git_head=head, model=last_update.model)

async def create_run_context(
    command: OpenWikiCommand,
    cwd: str,
    output_mode: OpenWikiOutputMode = "repository",
) -> RunContext:
    last_update = await read_last_update(cwd, output_mode)
    wiki_goal = await read_run_wiki_goal(cwd, output_mode)

    if command == "chat":
        return RunContext(
            lastUpdate=last_update,
            gitSummary="Not applicable for chat.",
            wikiGoal=wiki_goal,
        )

    if output_mode == "local-wiki":
        return RunContext(
            lastUpdate=last_update,
            gitSummary="Local wiki mode: connector source evidence is provided through raw data paths and OpenWiki connector tools. Git repository diff context is not used for this run.",
            wikiGoal=wiki_goal,
        )

    git_summary = await create_git_summary(command, cwd, last_update)
    return RunContext(
        lastUpdate=last_update,
        gitSummary=git_summary,
        wikiGoal=wiki_goal,
    )

async def read_run_wiki_goal(
    cwd: str,
    output_mode: OpenWikiOutputMode,
) -> Optional[str]:
    if output_mode == "repository":
        return await read_repository_wiki_instructions(cwd)
    config = await read_openwiki_onboarding_config()
    return config.get("wikiGoal")

async def write_last_update_metadata(
    command: OpenWikiCommand,
    cwd: str,
    model_id: str,
    output_mode: OpenWikiOutputMode = "repository",
) -> None:
    metadata_file = get_metadata_file_path(cwd, output_mode)
    git_head = await get_git_head(cwd) if output_mode == "repository" else None

    metadata = {
        "updatedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
        "command": command,
        "gitHead": git_head,
        "model": model_id,
    }

    os.makedirs(os.path.dirname(metadata_file), exist_ok=True)
    with open(metadata_file, "w", encoding="utf-8") as f:
        f.write(json.dumps(metadata, indent=2) + "\n")

async def persist_run_metadata_if_changed(
    command: OpenWikiCommand,
    cwd: str,
    model_id: str,
    output_mode: OpenWikiOutputMode,
    snapshot_before: Optional[str],
) -> bool:
    if command == "chat" or snapshot_before is None:
        return False

    snapshot_after = await create_openwiki_content_snapshot(cwd, output_mode)
    if snapshot_before == snapshot_after:
        return False

    await write_last_update_metadata(command, cwd, model_id, output_mode)
    return True

async def create_openwiki_content_snapshot(
    cwd: str,
    output_mode: OpenWikiOutputMode = "repository",
) -> str:
    openwiki_dir = get_wiki_content_root(cwd, output_mode)
    hasher = hashlib.sha256()
    await add_directory_to_snapshot(hasher, openwiki_dir, "")
    return hasher.hexdigest()

async def read_last_update(
    cwd: str,
    output_mode: OpenWikiOutputMode,
) -> Optional[UpdateMetadata]:
    metadata_file = get_metadata_file_path(cwd, output_mode)
    try:
        with open(metadata_file, "r", encoding="utf-8") as f:
            raw_metadata = f.read()
        parsed_metadata = json.loads(raw_metadata)

        if (
            isinstance(parsed_metadata.get("updatedAt"), str)
            and isinstance(parsed_metadata.get("command"), str)
            and isinstance(parsed_metadata.get("model"), str)
        ):
            cmd: OpenWikiCommand = "init" if parsed_metadata["command"] == "init" else "update"
            git_head = parsed_metadata.get("gitHead")
            return UpdateMetadata(
                updatedAt=parsed_metadata["updatedAt"],
                command=cmd,
                model=parsed_metadata["model"],
                gitHead=git_head if isinstance(git_head, str) else None,
            )
        return None
    except Exception as error:
        if is_file_not_found_error(error) or isinstance(error, json.JSONDecodeError):
            return None
        raise error

async def add_directory_to_snapshot(
    hasher: Any,
    directory: str,
    relative_directory: str,
) -> None:
    try:
        entries = list(os.scandir(directory))
    except Exception as error:
        if is_expected_snapshot_race_error(error):
            hasher.update(b"missing")
            return
        raise error

    sorted_entries = sorted(entries, key=lambda e: e.name)
    for entry in sorted_entries:
        relative_path = os.path.join(relative_directory, entry.name)
        relative_path_norm = relative_path.replace("\\", "/")

        if (
            relative_path_norm == os.path.basename(UPDATE_METADATA_PATH)
            or relative_path_norm == LOCAL_WIKI_METADATA_PATH
        ):
            continue

        try:
            if entry.is_dir(follow_symlinks=False):
                hasher.update(f"dir:{relative_path_norm}\0".encode("utf-8"))
                await add_directory_to_snapshot(hasher, entry.path, relative_path)
                continue

            if entry.is_file(follow_symlinks=False):
                content = await read_snapshot_file(entry.path)
                if content is None:
                    continue
                hasher.update(f"file:{relative_path_norm}\0".encode("utf-8"))
                hasher.update(content)
                hasher.update(b"\0")
        except Exception as error:
            if is_expected_snapshot_race_error(error):
                continue
            raise error

def get_wiki_content_root(
    cwd: str,
    output_mode: OpenWikiOutputMode,
) -> str:
    if output_mode == "local-wiki":
        return cwd
    return os.path.join(cwd, OPEN_WIKI_DIR)

def get_metadata_file_path(
    cwd: str,
    output_mode: OpenWikiOutputMode,
) -> str:
    if output_mode == "local-wiki":
        return os.path.join(cwd, LOCAL_WIKI_METADATA_PATH)
    return os.path.join(cwd, UPDATE_METADATA_PATH)

async def read_snapshot_file(file_path: str) -> Optional[bytes]:
    try:
        with open(file_path, "rb") as f:
            return f.read()
    except Exception as error:
        if is_expected_snapshot_race_error(error):
            return None
        raise error

async def create_git_summary(
    command: OpenWikiCommand,
    cwd: str,
    last_update: Optional[UpdateMetadata],
) -> str:
    sections: List[str] = []
    status = await run_git(cwd, ["status", "--short"])
    head = await get_git_head(cwd)

    sections.append(format_git_section("git status --short", status))
    sections.append(format_git_section("git rev-parse HEAD", head or "(unknown)"))

    if command == "update" and last_update and last_update.gitHead:
        log_since_last_head = await run_git(cwd, [
            "log",
            f"{last_update.gitHead}..HEAD",
            "--name-status",
            "--oneline",
        ])
        sections.append(
            format_git_section(
                f"git log {last_update.gitHead}..HEAD --name-status --oneline",
                log_since_last_head,
            )
        )
    elif command == "update" and last_update and last_update.updatedAt:
        log_since_last_update = await run_git(cwd, [
            "log",
            "--since",
            last_update.updatedAt,
            "--name-status",
            "--oneline",
        ])
        sections.append(
            format_git_section(
                f"git log --since {last_update.updatedAt} --name-status --oneline",
                log_since_last_update,
            )
        )
    else:
        recent_log = await run_git(cwd, [
            "log",
            "--max-count=20",
            "--name-status",
            "--oneline",
        ])
        if command == "update":
            sections.append("No prior OpenWiki update timestamp was found.")
        sections.append(
            format_git_section(
                "git log --max-count=20 --name-status --oneline",
                recent_log,
            )
        )

    diff = await run_git(cwd, ["diff", "--name-status", "HEAD"])
    sections.append(format_git_section("git diff --name-status HEAD", diff))

    return "\n\n".join(sections)

async def get_git_head(cwd: str) -> Optional[str]:
    head = await run_git(cwd, ["rev-parse", "--verify", "-q", "HEAD"])
    return head if len(head) > 0 else None

async def run_git(cwd: str, args: List[str]) -> str:
    try:
        proc = await asyncio.create_subprocess_exec(
            "git",
            "--no-pager",
            *args,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=cwd,
        )
        stdout, stderr = await proc.communicate()
        stdout_str = stdout.decode("utf-8", errors="replace").strip()
        stderr_str = stderr.decode("utf-8", errors="replace").strip()
        return "\n".join(filter(None, [stdout_str, stderr_str])).strip()
    except OSError as error:
        raise error

def format_git_section(command: str, output: str) -> str:
    return f"$ {command}\n{output if len(output) > 0 else '(no output)'}"

def is_update_metadata_status_line(line: str) -> bool:
    status_path = line[3:].strip() if len(line) > 3 else line.strip()
    normalized_path = status_path.replace("\\", "/")
    return (
        normalized_path == UPDATE_METADATA_PATH
        or normalized_path.endswith(f" -> {UPDATE_METADATA_PATH}")
    )

async def get_changed_paths_since_last_update(
    cwd: str,
    git_head: str,
) -> List[str]:
    diff = await run_git(cwd, ["diff", "--name-only", f"{git_head}..HEAD"])
    return [
        normalize_git_path(line)
        for line in diff.split("\n")
        if line.strip()
    ]

def is_openwiki_path(changed_path: str) -> bool:
    return (
        changed_path == OPEN_WIKI_DIR or changed_path.startswith(f"{OPEN_WIKI_DIR}/")
    )

def normalize_git_path(value: str) -> str:
    return value.strip().replace("\\", "/")
