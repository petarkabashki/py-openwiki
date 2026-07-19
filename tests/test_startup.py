import os
import shutil
import tempfile
import json
import subprocess
import pytest
from openwiki_py.commands import RunCommand, ErrorCommand
from openwiki_py.startup import resolve_startup_command

def run_git(cwd: str, args: list[str]) -> str:
    res = subprocess.run(["git"] + args, capture_output=True, text=True, cwd=cwd)
    return res.stdout.strip()

@pytest.fixture
def repo_dir():
    temp_dir = tempfile.mkdtemp(prefix="openwiki-startup-test-")
    run_git(temp_dir, ["init"])
    run_git(temp_dir, ["config", "user.email", "test@example.com"])
    run_git(temp_dir, ["config", "user.name", "OpenWiki Test"])
    
    readme_path = os.path.join(temp_dir, "README.md")
    with open(readme_path, "w", encoding="utf-8") as f:
        f.write("# Test Repo\n")
        
    openwiki_dir = os.path.join(temp_dir, "openwiki")
    os.makedirs(openwiki_dir, exist_ok=True)
    
    quickstart_path = os.path.join(openwiki_dir, "quickstart.md")
    with open(quickstart_path, "w", encoding="utf-8") as f:
        f.write("# Quickstart\n")
        
    run_git(temp_dir, ["add", "."])
    run_git(temp_dir, ["commit", "-m", "initial"])
    
    yield temp_dir
    shutil.rmtree(temp_dir, ignore_errors=True)

def write_last_update(repo: str, git_head: str) -> None:
    metadata = {
        "updatedAt": "2026-07-19T05:00:00.000Z",
        "command": "update",
        "gitHead": git_head,
        "model": "test-model",
    }
    openwiki_dir = os.path.join(repo, "openwiki")
    os.makedirs(openwiki_dir, exist_ok=True)
    metadata_path = os.path.join(openwiki_dir, ".last-update.json")
    with open(metadata_path, "w", encoding="utf-8") as f:
        f.write(json.dumps(metadata, indent=2) + "\n")

@pytest.fixture(autouse=True)
def clean_env():
    original_provider = os.environ.get("OPENWIKI_PROVIDER")
    original_openrouter_key = os.environ.get("OPENROUTER_API_KEY")
    
    os.environ["OPENWIKI_PROVIDER"] = "openrouter"
    os.environ.pop("OPENROUTER_API_KEY", None)
    
    yield
    
    if original_provider is None:
        os.environ.pop("OPENWIKI_PROVIDER", None)
    else:
        os.environ["OPENWIKI_PROVIDER"] = original_provider
        
    if original_openrouter_key is None:
        os.environ.pop("OPENROUTER_API_KEY", None)
    else:
        os.environ["OPENROUTER_API_KEY"] = original_openrouter_key

def update_print_command(**kwargs) -> RunCommand:
    defaults = {
        "command": "update",
        "dryRun": False,
        "mode": "code",
        "modeSource": "default",
        "modelId": None,
        "print": True,
        "shouldStart": True,
        "userMessage": None,
        "telemetryFile": None,
    }
    defaults.update(kwargs)
    return RunCommand(**defaults)

@pytest.mark.asyncio
async def test_fails_fast_for_non_tty_interactive_chat():
    cmd = RunCommand(
        command="chat",
        dryRun=False,
        mode="code",
        modeSource="default",
        modelId=None,
        print=False,
        shouldStart=False,
        userMessage=None,
        telemetryFile=None,
    )
    result = await resolve_startup_command(cmd, is_stdin_tty=False)
    assert isinstance(result, ErrorCommand)
    assert result.exitCode == 1
    assert "Interactive chat requires a terminal" in result.message

@pytest.mark.asyncio
async def test_allows_clean_update_print_noop_without_credentials(repo_dir):
    head = run_git(repo_dir, ["rev-parse", "HEAD"])
    write_last_update(repo_dir, head)
    
    command = update_print_command()
    result = await resolve_startup_command(command, cwd=repo_dir, is_stdin_tty=False)
    assert result == command

@pytest.mark.asyncio
async def test_requires_credentials_when_update_print_has_changes(repo_dir):
    head = run_git(repo_dir, ["rev-parse", "HEAD"])
    write_last_update(repo_dir, head)
    
    readme_path = os.path.join(repo_dir, "README.md")
    with open(readme_path, "a", encoding="utf-8") as f:
        f.write("Changed\n")
        
    command = update_print_command()
    result = await resolve_startup_command(command, cwd=repo_dir, is_stdin_tty=False)
    
    assert isinstance(result, ErrorCommand)
    assert result.exitCode == 1
    assert "OPENROUTER_API_KEY is required" in result.message

@pytest.mark.asyncio
async def test_requires_credentials_when_update_message_supplied(repo_dir):
    head = run_git(repo_dir, ["rev-parse", "HEAD"])
    write_last_update(repo_dir, head)
    
    command = update_print_command(userMessage="refresh API docs")
    result = await resolve_startup_command(command, cwd=repo_dir, is_stdin_tty=False)
    
    assert isinstance(result, ErrorCommand)
    assert result.exitCode == 1
    assert "OPENROUTER_API_KEY is required" in result.message
