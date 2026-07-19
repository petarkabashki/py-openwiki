import os
import tempfile
import shutil
import pytest
from unittest.mock import patch
from openwiki_py.agent.docs_only_backend import OpenWikiLocalShellBackend
from openwiki_py.agent.index_middleware import (
    synchronize_wiki_indexes,
)

def document(title: str, description: str) -> str:
    return f"---\ntype: Reference\ntitle: {repr(title)}\ndescription: {repr(description)}\n---\n\n# {title}\n"

@pytest.fixture
def temp_dir():
    d = tempfile.mkdtemp(prefix="openwiki-index-test-")
    yield d
    shutil.rmtree(d, ignore_errors=True)

def get_backend(root_dir, output_mode="repository"):
    return OpenWikiLocalShellBackend(
        docsOnly=True,
        outputMode=output_mode,
        rootDir=root_dir,
        virtualMode=True,
    )

@pytest.mark.asyncio
async def test_creates_deterministic_indexes_for_every_directory(temp_dir):
    backend = get_backend(temp_dir)
    backend.write(
        "/openwiki/quickstart.md",
        document("Quickstart", "Start here."),
    )
    backend.write(
        "/openwiki/architecture/overview.md",
        document("Architecture overview", "How the system is structured."),
    )

    await synchronize_wiki_indexes(backend, "repository")

    with open(os.path.join(temp_dir, "openwiki/index.md"), "r", encoding="utf-8") as f:
        root_index = f.read()
    with open(os.path.join(temp_dir, "openwiki/architecture/index.md"), "r", encoding="utf-8") as f:
        architecture_index = f.read()

    assert 'okf_version: "0.1"' in root_index
    assert "type: Documentation Index" not in root_index
    assert "- [Quickstart](quickstart.md) - Start here." in root_index
    assert "# Directories\n\n- [architecture](architecture/)" in root_index
    assert "architecture/) -" not in root_index
    assert "- [Architecture overview](overview.md) - How the system is structured." in architecture_index

@pytest.mark.asyncio
async def test_uses_okf_version_frontmatter_only_at_bundle_root(temp_dir):
    backend = get_backend(temp_dir)
    backend.write(
        "/openwiki/quickstart.md",
        document("Quickstart", "Start here."),
    )
    backend.write(
        "/openwiki/architecture/overview.md",
        document("Architecture", "System structure."),
    )

    await synchronize_wiki_indexes(backend, "repository")

    with open(os.path.join(temp_dir, "openwiki/index.md"), "r", encoding="utf-8") as f:
        root_index = f.read()
    with open(os.path.join(temp_dir, "openwiki/architecture/index.md"), "r", encoding="utf-8") as f:
        nested_index = f.read()

    assert root_index.startswith('---\nokf_version: "0.1"\n---\n\n# Files')
    assert "type: Documentation Index" not in root_index
    assert nested_index.startswith("# Files")
    assert "---" not in nested_index

@pytest.mark.asyncio
async def test_does_not_rewrite_an_index_that_is_already_current(temp_dir):
    backend = get_backend(temp_dir)
    backend.write(
        "/openwiki/page.md",
        document("Page", "A stable page."),
    )
    await synchronize_wiki_indexes(backend, "repository")

    with patch.object(backend, "edit", wraps=backend.edit) as mock_edit:
        await synchronize_wiki_indexes(backend, "repository")
        mock_edit.assert_not_called()

@pytest.mark.asyncio
async def test_repairs_stale_indexes_and_ignores_control_markdown(temp_dir):
    backend = get_backend(temp_dir)
    backend.write(
        "/openwiki/page.md",
        document("Page", "Current description."),
    )
    backend.write("/openwiki/INSTRUCTIONS.md", "No front matter.")
    backend.write("/openwiki/_plan.md", "Temporary plan.")
    await synchronize_wiki_indexes(backend, "repository")

    index_path = "/openwiki/index.md"
    with open(os.path.join(temp_dir, "openwiki/index.md"), "r", encoding="utf-8") as f:
        current = f.read()
    backend.edit(index_path, current, "stale")
    await synchronize_wiki_indexes(backend, "repository")

    with open(os.path.join(temp_dir, "openwiki/index.md"), "r", encoding="utf-8") as f:
        repaired = f.read()

    assert "Current description." in repaired
    assert "INSTRUCTIONS.md" not in repaired
    assert "_plan.md" not in repaired

@pytest.mark.asyncio
async def test_does_not_index_the_reserved_okf_log_document(temp_dir):
    backend = get_backend(temp_dir)
    backend.write(
        "/openwiki/page.md",
        document("Page", "Current description."),
    )
    backend.write(
        "/openwiki/log.md",
        "# Directory Update Log\n\n## 2026-07-16\n- **Update**: Changed page.\n",
    )

    await synchronize_wiki_indexes(backend, "repository")

    with open(os.path.join(temp_dir, "openwiki/index.md"), "r", encoding="utf-8") as f:
        index = f.read()
    assert "log.md" not in index

@pytest.mark.asyncio
async def test_indexes_a_valid_okf_file_without_an_optional_description(temp_dir):
    backend = get_backend(temp_dir)
    backend.write(
        "/openwiki/page.md",
        "---\ntype: Reference\ntitle: Page\n---\n",
    )

    await synchronize_wiki_indexes(backend, "repository")

    with open(os.path.join(temp_dir, "openwiki/index.md"), "r", encoding="utf-8") as f:
        index = f.read()
    assert "- [Page](page.md)\n" in index
    assert "undefined" not in index

@pytest.mark.asyncio
async def test_parses_quoted_and_folded_yaml_descriptions(temp_dir):
    backend = get_backend(temp_dir)
    backend.write(
        "/openwiki/quoted.md",
        "---\ntype: Reference\ntitle: 'Quoted: page'\ndescription: \"A description: with a colon.\"\n---\n",
    )
    backend.write(
        "/openwiki/folded.md",
        "---\ntype: Reference\ntitle: Folded\ndescription: >-\n  A folded\n  description.\n---\n",
    )

    await synchronize_wiki_indexes(backend, "repository")

    with open(os.path.join(temp_dir, "openwiki/index.md"), "r", encoding="utf-8") as f:
        index = f.read()
    assert "- [Quoted: page](quoted.md) - A description: with a colon." in index
    assert "- [Folded](folded.md) - A folded description." in index

@pytest.mark.asyncio
async def test_rejects_malformed_and_duplicate_yaml(temp_dir):
    for frontmatter in [
        "type: [unterminated\ndescription: Page",
        "type: Reference\ndescription: First\ndescription: Second",
    ]:
        backend = get_backend(temp_dir)
        backend.write("/openwiki/page.md", f"---\n{frontmatter}\n---\n")

        with pytest.raises(Exception) as exc_info:
            await synchronize_wiki_indexes(backend, "repository")
        assert "/openwiki/page.md contains invalid YAML front matter:" in str(exc_info.value)

@pytest.mark.parametrize(
    "title,description",
    [
        ["123", "[one, two]"],
        ["[one, two]", "{ text: nested }"],
        ["{ text: nested }", ""],
    ]
)
@pytest.mark.asyncio
async def test_falls_back_when_optional_title_and_description_are_not_usable_strings(temp_dir, title, description):
    backend = get_backend(temp_dir)
    backend.write(
        "/openwiki/page.md",
        f"---\ntype: Reference\ntitle: {title}\ndescription: {description}\n---\n",
    )

    await synchronize_wiki_indexes(backend, "repository")

    with open(os.path.join(temp_dir, "openwiki/index.md"), "r", encoding="utf-8") as f:
        index = f.read()
    assert "- [page](page.md)\n" in index
    assert " - " not in index

@pytest.mark.asyncio
async def test_supports_local_wiki_root_and_empty_directories(temp_dir):
    backend = get_backend(temp_dir, output_mode="local-wiki")
    backend.write(
        "/quickstart.md",
        document("Quickstart", "Start here."),
    )
    os.mkdir(os.path.join(temp_dir, "empty"))

    await synchronize_wiki_indexes(backend, "local-wiki")

    with open(os.path.join(temp_dir, "index.md"), "r", encoding="utf-8") as f:
        index = f.read()
    assert "- [empty](empty/)" in index

    with open(os.path.join(temp_dir, "empty/index.md"), "r", encoding="utf-8") as f:
        empty_index = f.read()
    assert empty_index == "# Files\n"
