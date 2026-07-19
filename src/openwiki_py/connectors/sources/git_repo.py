import os
import re
import datetime
import subprocess
from typing import Any, Dict, List, Optional
from openwiki_py.connectors.io import (
    create_run_id,
    read_connector_config,
    read_connector_state,
    update_state_with_run,
    write_connector_state,
    write_raw_json,
)

def is_safe_repo_id(value: str) -> bool:
    """Matches a safe alphanumeric repository slug name pattern."""
    return bool(re.match(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$", value))

def run_git(cwd: str, args: List[str]) -> str:
    """Executes a git command synchronously inside the specified directory."""
    result = subprocess.run(
        ["git"] + args,
        cwd=cwd,
        capture_output=True,
        text=True,
        check=True
    )
    return result.stdout.strip()

def create_repo_manifest(repo_id: str, repo_path: str) -> Dict[str, Any]:
    """Generates the metadata manifest (current head, status details, commit history) for a repository."""
    branch = run_git(repo_path, ["rev-parse", "--abbrev-ref", "HEAD"])
    head = run_git(repo_path, ["rev-parse", "HEAD"])
    
    recent_commits_raw = run_git(repo_path, ["log", "--max-count=20", "--name-status", "--oneline"])
    recent_commits = [line for line in recent_commits_raw.splitlines() if line]
    
    status = run_git(repo_path, ["status", "--short"])
    
    changed_files_raw = run_git(repo_path, ["diff", "--name-status", "HEAD"])
    changed_files = [line for line in changed_files_raw.splitlines() if line]
    
    return {
        "branch": branch,
        "changedFiles": changed_files,
        "head": head,
        "id": repo_id,
        "path": repo_path,
        "recentCommits": recent_commits,
        "status": status,
    }

def ingest(options: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Reads configured local repositories, generates metadata manifests, and registers raw files runs."""
    if options is None:
        options = {}
        
    run_id = create_run_id()
    config = read_connector_config("git-repo", {"repos": []})
    state = read_connector_state("git-repo")
    
    warnings: List[str] = []
    raw_files: List[str] = []
    
    repos = config.get("repos", [])
    if not repos:
        return {
            "connectorId": "git-repo",
            "message": "No local repositories configured. Add repos to ~/.openwiki/connectors/git-repo/config.json.",
            "rawFiles": raw_files,
            "runId": run_id,
            "statePath": "~/.openwiki/connectors/git-repo/state.json",
            "status": "skipped",
            "warnings": warnings,
        }
        
    limit = options.get("limit", len(repos))
    manifests = []
    
    for repo in repos[:limit]:
        repo_id = repo.get("id")
        repo_path = repo.get("path")
        
        if not repo_id or not repo_path:
            continue
            
        if not is_safe_repo_id(repo_id):
            warnings.append(f"Skipped repo with unsafe id: {repo_id}")
            continue
            
        resolved_path = os.path.abspath(repo_path)
        try:
            manifest = create_repo_manifest(repo_id, resolved_path)
            manifests.append(manifest)
        except Exception as e:
            warnings.append(f"{repo_id}: {str(e)}")
            
    manifest_path = write_raw_json("git-repo", run_id, "manifest.json", {
        "generatedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "repos": manifests,
    })
    raw_files.append(manifest_path)
    
    # Update state
    next_state = update_state_with_run(state, {
        "at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "rawFiles": raw_files,
        "runId": run_id,
        "status": "success" if manifests else "skipped",
        "warnings": warnings,
    })
    
    latest_ids = state.get("latestIds", {})
    for manifest in manifests:
        latest_ids[manifest["id"]] = manifest["head"]
    next_state["latestIds"] = latest_ids
    
    write_connector_state("git-repo", next_state)
    
    return {
        "connectorId": "git-repo",
        "message": f"Wrote {len(manifests)} local git repo manifest(s).",
        "rawFiles": raw_files,
        "runId": run_id,
        "statePath": "~/.openwiki/connectors/git-repo/state.json",
        "status": "success" if manifests else "skipped",
        "warnings": warnings,
    }

def create_git_repo_connector() -> Dict[str, Any]:
    """Returns the git-repo connector definition runtime package."""
    return {
        "backend": "local-git",
        "description": "Reads local cloned Git repositories and writes compact manifests for the update agent.",
        "displayName": "Local Git repositories",
        "id": "git-repo",
        "requiredEnv": [],
        "supportsAgenticDiscovery": True,
        "ingest": ingest,
    }
