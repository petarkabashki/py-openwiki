import json
import tempfile
import subprocess
from unittest import mock
from pathlib import Path
from openwiki_py.connectors.sources.git_repo import (
    is_safe_repo_id,
    ingest,
)
from openwiki_py.openwiki_home import (
    get_connector_config_path,
    get_connector_state_path,
    get_connector_raw_dir,
)

def test_is_safe_repo_id():
    assert is_safe_repo_id("my-repo") is True
    assert is_safe_repo_id("another_repo.1") is True
    assert is_safe_repo_id("") is False
    assert is_safe_repo_id("invalid/id") is False
    assert is_safe_repo_id("a" * 81) is False

def test_git_repo_connector_returns_skipped_when_no_repos():
    # Setup clean home mock
    with tempfile.TemporaryDirectory() as tmpdir:
        with mock.patch("openwiki_py.openwiki_home.openwiki_home_dir", Path(tmpdir)):
            res = ingest()
            assert res["status"] == "skipped"
            assert "No local repositories configured" in res["message"]

def test_git_repo_connector_compiles_manifest_and_state():
    with tempfile.TemporaryDirectory() as tmpdir:
        home_path = Path(tmpdir)
        with mock.patch("openwiki_py.openwiki_home.openwiki_home_dir", home_path):
            # Create a mock repository directory with a git repo
            repo_dir = home_path / "mock-repo"
            repo_dir.mkdir()
            
            # Initialize a real Git repository in the mock dir
            subprocess.run(["git", "init"], cwd=str(repo_dir), check=True)
            subprocess.run(["git", "config", "user.email", "test@openwiki.com"], cwd=str(repo_dir), check=True)
            subprocess.run(["git", "config", "user.name", "test-user"], cwd=str(repo_dir), check=True)
            
            # Commit a file so HEAD exists
            test_file = repo_dir / "README.md"
            test_file.write_text("Hello OpenWiki\n")
            subprocess.run(["git", "add", "README.md"], cwd=str(repo_dir), check=True)
            subprocess.run(["git", "commit", "-m", "initial commit"], cwd=str(repo_dir), check=True)
            
            # Write connector configuration
            config_path = get_connector_config_path("git-repo")
            config_data = {
                "repos": [
                    {"id": "mock-repo", "path": str(repo_dir)}
                ]
            }
            config_path.parent.mkdir(parents=True, exist_ok=True)
            with open(config_path, "w") as f:
                json.dump(config_data, f)
                
            # Run ingestion
            res = ingest()
            assert res["status"] == "success"
            assert "Wrote 1 local git" in res["message"]
            
            # Verify manifest.json exists in raw runs
            raw_dir = get_connector_raw_dir("git-repo")
            run_id = res["runId"]
            manifest_file = raw_dir / run_id / "manifest.json"
            assert manifest_file.exists()
            
            with open(manifest_file, "r") as f:
                manifest_data = json.load(f)
            assert "repos" in manifest_data
            assert len(manifest_data["repos"]) == 1
            assert manifest_data["repos"][0]["id"] == "mock-repo"
            assert manifest_data["repos"][0]["branch"] in ("master", "main")
            
            # Verify state.json exists
            state_path = get_connector_state_path("git-repo")
            assert state_path.exists()
            with open(state_path, "r") as f:
                state_data = json.load(f)
            assert "latestIds" in state_data
            assert "mock-repo" in state_data["latestIds"]
