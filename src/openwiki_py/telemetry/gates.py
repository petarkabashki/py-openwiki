import os
from typing import Optional

def is_truthy_env(value: Optional[str]) -> bool:
    if value is None:
        return False
    normalized = value.strip().lower()
    return normalized not in ("", "0", "false")

def is_telemetry_disabled() -> bool:
    return (
        is_truthy_env(os.environ.get("OPENWIKI_TELEMETRY_DISABLED"))
        or is_truthy_env(os.environ.get("DO_NOT_TRACK"))
    )

def is_ci_environment() -> bool:
    # Check common CI environment variables
    ci_vars = ("CI", "CONTINUOUS_INTEGRATION", "GITHUB_ACTIONS", "GITLAB_CI", 
               "CIRCLECI", "TRAVIS", "JENKINS_URL", "BUILDKITE")
    return (
        any(var in os.environ for var in ci_vars)
        or is_truthy_env(os.environ.get("OPENWIKI_SCHEDULED"))
    )

def ci_sentinel_id() -> str:
    # Best-effort provider detection matching TS
    provider = "unknown"
    if "GITHUB_ACTIONS" in os.environ:
        provider = "github-actions"
    elif "GITLAB_CI" in os.environ:
        provider = "gitlab"
    elif "CIRCLECI" in os.environ:
        provider = "circleci"
    elif "TRAVIS" in os.environ:
        provider = "travis"
    elif "JENKINS_URL" in os.environ:
        provider = "jenkins"
    elif "BUILDKITE" in os.environ:
        provider = "buildkite"
        
    return f"ci-{provider}"

def notice_suppressed() -> bool:
    return is_telemetry_disabled() or is_ci_environment()

def is_production_build() -> bool:
    path = os.path.abspath(__file__)
    return "site-packages" in path or "dist-packages" in path or ".venv" not in path
