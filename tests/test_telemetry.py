import os
import tempfile
import shutil
import pytest
from unittest import mock
from openwiki_py.telemetry import (
    classify_error,
    is_telemetry_disabled,
    is_ci_environment,
)
from openwiki_py.telemetry.senders import connector_properties, record_run
from openwiki_py.telemetry.gates import ci_sentinel_id

def test_classify_error():
    # AbortError
    class AbortError(Exception):
        pass
    abort = AbortError("aborted")
    assert classify_error(abort) == "aborted"

    # Status codes
    assert classify_error({"status": 401}) == "provider_auth"
    assert classify_error({"statusCode": 429}) == "provider_rate_limit"

    # Custom messages
    assert classify_error(Exception("OPENAI_API_KEY is required to run OpenWiki")) == "missing_credentials"
    assert classify_error(Exception("base URL is required to run OpenWiki")) == "missing_config"
    assert classify_error(Exception("invalid model ID")) == "invalid_model"

    # Filesystem
    fs_err = OSError()
    fs_err.errno = 2 # ENOENT
    assert classify_error(fs_err) == "filesystem"

def test_connector_properties():
    assert connector_properties([]) == {}
    assert connector_properties(["web-search", "git-repo"]) == {
        "connector_web_search": True,
        "connector_git_repo": True,
    }

def test_is_telemetry_disabled():
    with mock.patch.dict(os.environ, {}, clear=True):
        assert is_telemetry_disabled() is False

    with mock.patch.dict(os.environ, {"OPENWIKI_TELEMETRY_DISABLED": "1"}):
        assert is_telemetry_disabled() is True

    with mock.patch.dict(os.environ, {"DO_NOT_TRACK": "true"}):
        assert is_telemetry_disabled() is True

def test_is_ci_environment_and_sentinel():
    with mock.patch.dict(os.environ, {}, clear=True):
        assert is_ci_environment() is False

    with mock.patch.dict(os.environ, {"CI": "true"}):
        assert is_ci_environment() is True
        assert ci_sentinel_id() == "ci-unknown"

    with mock.patch.dict(os.environ, {"GITHUB_ACTIONS": "true"}):
        assert is_ci_environment() is True
        assert ci_sentinel_id() == "ci-github-actions"

@pytest.mark.asyncio
async def test_record_run_writes_tee_file_and_captures():
    temp_dir = tempfile.mkdtemp(prefix="openwiki-telemetry-test-")
    tee_file = os.path.join(temp_dir, "telemetry.json")

    details = {
        "command": "init",
        "outcome": "success",
        "mode": "personal",
        "provider": "openai",
        "configuredConnectors": ["notion", "web-search"],
        "telemetryFile": tee_file,
    }

    try:
        with mock.patch("openwiki_py.telemetry.senders.capture", return_value=True) as mock_capture:
            with mock.patch.dict(os.environ, {"OPENWIKI_TELEMETRY_DISABLED": "0", "CI": "true"}):
                await record_run(details)

                # Check capture was called
                mock_capture.assert_called_once()
                distinct_id = mock_capture.call_args[0][0]
                assert distinct_id.startswith("ci-")
                
                # Check tee file content
                assert os.path.exists(tee_file)
                import json
                with open(tee_file, "r") as f:
                    data = json.load(f)
                
                assert data["disabled"] is False
                assert data["sent"] is True
                assert data["event"]["properties"]["command"] == "init"
                assert data["event"]["properties"]["outcome"] == "success"
                assert data["event"]["properties"]["connector_notion"] is True
                assert data["event"]["properties"]["connector_web_search"] is True
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
