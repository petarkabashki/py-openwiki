import os
import tempfile
import shutil
from openwiki_py.agent.docs_only_backend import (
    OpenWikiLocalShellBackend,
    is_openwiki_docs_path,
    MUTATION_PATH_METADATA_KEY,
)

def test_recognizes_only_openwiki_virtual_paths_as_docs_paths():
    assert is_openwiki_docs_path("/openwiki/architecture.md") is True
    assert is_openwiki_docs_path("openwiki/architecture.md") is True
    assert is_openwiki_docs_path("\\openwiki\\operations.md") is True
    assert is_openwiki_docs_path("/penwiki/architecture.md") is False
    assert is_openwiki_docs_path("/AGENTS.md") is False
    assert is_openwiki_docs_path("/home/runner/openwiki/architecture.md") is False

def test_refuses_init_update_writes_outside_openwiki():
    root_dir = tempfile.mkdtemp(prefix="openwiki-backend-")
    try:
        backend = OpenWikiLocalShellBackend(
            docsOnly=True,
            rootDir=root_dir,
            virtualMode=True,
        )

        # Successful write inside /openwiki/
        write_res = backend.write("/openwiki/architecture.md", "ok")
        assert write_res.error is None
        assert write_res.path == "/openwiki/architecture.md"
        assert hasattr(write_res, "metadata")
        assert write_res.metadata[MUTATION_PATH_METADATA_KEY] == "/openwiki/architecture.md"

        with open(os.path.join(root_dir, "openwiki/architecture.md"), "r", encoding="utf-8") as f:
            assert f.read() == "ok"

        # Refused write outside
        penwiki_write = backend.write("/penwiki/architecture.md", "bad")
        assert penwiki_write.error is not None
        assert "Refused path: /penwiki/architecture.md" in penwiki_write.error
        assert not hasattr(penwiki_write, "metadata") or MUTATION_PATH_METADATA_KEY not in penwiki_write.metadata

        # Refused edit outside
        agents_edit = backend.edit("/AGENTS.md", "old", "new")
        assert agents_edit.error is not None
        assert "Refused path: /AGENTS.md" in agents_edit.error
    finally:
        shutil.rmtree(root_dir, ignore_errors=True)

def test_allows_local_wiki_init_update_writes_at_wiki_virtual_root():
    root_dir = tempfile.mkdtemp(prefix="openwiki-backend-")
    try:
        backend = OpenWikiLocalShellBackend(
            docsOnly=True,
            outputMode="local-wiki",
            rootDir=root_dir,
            virtualMode=True,
        )

        write_res = backend.write("/quickstart.md", "ok")
        assert write_res.error is None
        assert write_res.path == "/quickstart.md"

        edit_res = backend.edit("/quickstart.md", "ok", "updated")
        assert edit_res.error is None
        assert edit_res.metadata[MUTATION_PATH_METADATA_KEY] == "/quickstart.md"

        with open(os.path.join(root_dir, "quickstart.md"), "r", encoding="utf-8") as f:
            assert f.read() == "updated"
    finally:
        shutil.rmtree(root_dir, ignore_errors=True)

def test_keeps_chat_mode_style_backends_unrestricted():
    root_dir = tempfile.mkdtemp(prefix="openwiki-backend-")
    try:
        backend = OpenWikiLocalShellBackend(
            docsOnly=False,
            rootDir=root_dir,
            virtualMode=True,
        )

        write_res = backend.write("/notes.md", "ok")
        assert write_res.error is None
        assert write_res.path == "/notes.md"

        with open(os.path.join(root_dir, "notes.md"), "r", encoding="utf-8") as f:
            assert f.read() == "ok"
    finally:
        shutil.rmtree(root_dir, ignore_errors=True)
