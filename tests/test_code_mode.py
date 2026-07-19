import os
import tempfile
import shutil
import pytest
from openwiki_py.code_mode import ensure_code_mode_repo_setup

SNIPPET_START = "<!-- OPENWIKI:START -->"
SNIPPET_END = "<!-- OPENWIKI:END -->"

@pytest.fixture
def temp_repo():
    repo = tempfile.mkdtemp(prefix="openwiki-code-mode-test-")
    yield repo
    shutil.rmtree(repo, ignore_errors=True)

def read_if_present(file_path: str) -> str:
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return ""

@pytest.mark.asyncio
async def test_creates_both_agents_md_and_claude_md(temp_repo):
    await ensure_code_mode_repo_setup(temp_repo)

    for file_name in ["AGENTS.md", "CLAUDE.md"]:
        content = read_if_present(os.path.join(temp_repo, file_name))
        assert content != ""
        assert SNIPPET_START in content
        assert SNIPPET_END in content
        assert "## OpenWiki" in content

@pytest.mark.asyncio
async def test_refreshes_openwiki_block_in_place_and_preserves_surrounding(temp_repo):
    existing = f"""# My Project

Hand-written guidance for coding agents.

{SNIPPET_START}
stale OpenWiki content
{SNIPPET_END}

Trailing notes that must survive.
"""
    claude_path = os.path.join(temp_repo, "CLAUDE.md")
    with open(claude_path, "w", encoding="utf-8") as f:
        f.write(existing)

    await ensure_code_mode_repo_setup(temp_repo)

    content = read_if_present(claude_path)
    assert "# My Project" in content
    assert "Hand-written guidance for coding agents." in content
    assert "Trailing notes that must survive." in content
    assert "stale OpenWiki content" not in content
    # Exactly one managed block
    assert content.count(SNIPPET_START) == 1

@pytest.mark.asyncio
async def test_appends_block_to_existing_file_without_markers(temp_repo):
    existing = "# Existing AGENTS\n\nDo not lose this line.\n"
    agents_path = os.path.join(temp_repo, "AGENTS.md")
    with open(agents_path, "w", encoding="utf-8") as f:
        f.write(existing)

    await ensure_code_mode_repo_setup(temp_repo)

    content = read_if_present(agents_path)
    assert "Do not lose this line." in content
    assert SNIPPET_START in content
    assert content.find("Do not lose this line.") < content.find(SNIPPET_START)

@pytest.mark.asyncio
async def test_is_idempotent_across_repeated_runs(temp_repo):
    await ensure_code_mode_repo_setup(temp_repo)
    claude_path = os.path.join(temp_repo, "CLAUDE.md")
    first = read_if_present(claude_path)
    
    await ensure_code_mode_repo_setup(temp_repo)
    second = read_if_present(claude_path)

    assert second == first

@pytest.mark.asyncio
async def test_workflow_includes_managed_paths(temp_repo):
    await ensure_code_mode_repo_setup(temp_repo)
    workflow_path = os.path.join(temp_repo, ".github", "workflows", "openwiki-update.yml")
    workflow = read_if_present(workflow_path)

    assert workflow != ""
    assert "add-paths: |" in workflow
    for managed_path in [
        "openwiki",
        "AGENTS.md",
        "CLAUDE.md",
        ".github/workflows/openwiki-update.yml",
    ]:
        assert managed_path in workflow
