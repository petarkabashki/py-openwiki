import os
import shutil
import tempfile
import json
import subprocess
import pytest
from openwiki_py.agent.utils import (
    get_update_noop_status,
    should_check_update_noop,
    create_openwiki_content_snapshot,
    persist_run_metadata_if_changed,
    create_run_context,
)

def run_git(cwd: str, args: list[str]) -> str:
    res = subprocess.run(["git"] + args, capture_output=True, text=True, cwd=cwd)
    return res.stdout.strip()

@pytest.fixture
def repo_dir():
    temp_dir = tempfile.mkdtemp(prefix="openwiki-noop-test-")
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

@pytest.mark.asyncio
async def test_detects_clean_update_as_noop(repo_dir):
    head = run_git(repo_dir, ["rev-parse", "HEAD"])
    write_last_update(repo_dir, head)
    status = await get_update_noop_status(repo_dir)
    assert status.shouldSkip is True

@pytest.mark.asyncio
async def test_does_not_skip_update_when_worktree_changed(repo_dir):
    head = run_git(repo_dir, ["rev-parse", "HEAD"])
    write_last_update(repo_dir, head)
    
    readme_path = os.path.join(repo_dir, "README.md")
    with open(readme_path, "a", encoding="utf-8") as f:
        f.write("Changed\n")
        
    status = await get_update_noop_status(repo_dir)
    assert status.shouldSkip is False

@pytest.mark.asyncio
async def test_skips_update_when_commits_only_touch_openwiki(repo_dir):
    head = run_git(repo_dir, ["rev-parse", "HEAD"])
    write_last_update(repo_dir, head)
    
    quickstart_path = os.path.join(repo_dir, "openwiki", "quickstart.md")
    with open(quickstart_path, "a", encoding="utf-8") as f:
        f.write("Updated\n")
        
    run_git(repo_dir, ["add", "openwiki/quickstart.md"])
    run_git(repo_dir, ["commit", "-m", "update openwiki docs"])
    
    status = await get_update_noop_status(repo_dir)
    assert status.shouldSkip is True

@pytest.mark.asyncio
async def test_does_not_skip_update_when_commits_touch_source(repo_dir):
    head = run_git(repo_dir, ["rev-parse", "HEAD"])
    write_last_update(repo_dir, head)
    
    readme_path = os.path.join(repo_dir, "README.md")
    with open(readme_path, "a", encoding="utf-8") as f:
        f.write("Changed\n")
        
    run_git(repo_dir, ["add", "README.md"])
    run_git(repo_dir, ["commit", "-m", "update readme"])
    
    status = await get_update_noop_status(repo_dir)
    assert status.shouldSkip is False

def test_should_check_update_noop():
    assert should_check_update_noop({"userMessage": "document the API"}) is False
    assert should_check_update_noop({"userMessage": None}) is True
    assert should_check_update_noop({"userMessage": "   "}) is True

@pytest.mark.asyncio
async def test_writes_metadata_when_wiki_content_changed(repo_dir):
    snapshot_before = await create_openwiki_content_snapshot(repo_dir, "repository")
    
    openwiki_dir = os.path.join(repo_dir, "openwiki")
    os.makedirs(openwiki_dir, exist_ok=True)
    index_path = os.path.join(openwiki_dir, "index.md")
    with open(index_path, "w", encoding="utf-8") as f:
        f.write("# Docs\n")
        
    written = await persist_run_metadata_if_changed(
        "init",
        repo_dir,
        "test-model",
        "repository",
        snapshot_before,
    )
    
    assert written is True
    
    metadata_path = os.path.join(openwiki_dir, ".last-update.json")
    assert os.path.exists(metadata_path)
    with open(metadata_path, "r", encoding="utf-8") as f:
        metadata = json.load(f)
    assert metadata["command"] == "init"
    assert metadata["model"] == "test-model"

@pytest.mark.asyncio
async def test_writes_metadata_in_local_wiki_mode(repo_dir):
    snapshot_before = await create_openwiki_content_snapshot(repo_dir, "local-wiki")
    
    index_path = os.path.join(repo_dir, "index.md")
    with open(index_path, "w", encoding="utf-8") as f:
        f.write("# Wiki\n")
        
    written = await persist_run_metadata_if_changed(
        "update",
        repo_dir,
        "test-model",
        "local-wiki",
        snapshot_before,
    )
    
    assert written is True
    metadata_path = os.path.join(repo_dir, ".last-update.json")
    assert os.path.exists(metadata_path)

@pytest.mark.asyncio
async def test_skips_when_wiki_content_is_unchanged(repo_dir):
    snapshot_before = await create_openwiki_content_snapshot(repo_dir, "repository")
    
    written = await persist_run_metadata_if_changed(
        "update",
        repo_dir,
        "test-model",
        "repository",
        snapshot_before,
    )
    
    assert written is False
    metadata_path = os.path.join(repo_dir, "openwiki", ".last-update.json")
    assert not os.path.exists(metadata_path)

@pytest.mark.asyncio
async def test_skips_for_chat_runs(repo_dir):
    written = await persist_run_metadata_if_changed(
        "chat",
        repo_dir,
        "test-model",
        "repository",
        None,
    )
    assert written is False
    metadata_path = os.path.join(repo_dir, "openwiki", ".last-update.json")
    assert not os.path.exists(metadata_path)

@pytest.mark.asyncio
async def test_create_run_context(repo_dir):
    # Tests create_run_context outputs
    context_chat = await create_run_context("chat", repo_dir, "repository")
    assert context_chat.gitSummary == "Not applicable for chat."
    
    context_local = await create_run_context("update", repo_dir, "local-wiki")
    assert "Local wiki mode:" in context_local.gitSummary
    
    context_repo = await create_run_context("update", repo_dir, "repository")
    assert "$ git status --short" in context_repo.gitSummary
