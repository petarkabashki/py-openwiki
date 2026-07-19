import os
import pytest
from unittest import mock
from openwiki_py.agent.runtime import (
    to_base36,
    create_thread_id,
    ensure_provider_credentials,
    ensure_provider_base_url,
    ensure_provider_secret_key,
    ensure_provider_region,
    resolve_model_id,
)
from openwiki_py.agent.types import OpenWikiRunOptions

def test_to_base36():
    assert to_base36(0) == "0"
    assert to_base36(10) == "a"
    assert to_base36(35) == "z"
    assert to_base36(36) == "10"
    assert to_base36(12345) == "9ix"

def test_create_thread_id():
    cwd = "/some/test/path"
    run_id = "test-run-id"
    thread_id = create_thread_id(cwd, run_id)
    assert thread_id.startswith("openwiki-")
    assert thread_id.endswith(f"-{run_id}")

def test_ensure_provider_credentials():
    # If key is missing, should raise ValueError
    with mock.patch("openwiki_py.agent.runtime.getMissingProviderEnvKey", return_value="OPENAI_API_KEY"):
        with mock.patch("openwiki_py.agent.runtime.getProviderCredentialHint", return_value="Please set OPENAI_API_KEY"):
            with mock.patch("openwiki_py.agent.runtime.getProviderLabel", return_value="OpenAI"):
                with pytest.raises(ValueError) as excinfo:
                    ensure_provider_credentials("openai")
                assert "OPENAI_API_KEY is required to run OpenWiki with OpenAI. Please set OPENAI_API_KEY" in str(excinfo.value)

    # If no key is missing, should pass
    with mock.patch("openwiki_py.agent.runtime.getMissingProviderEnvKey", return_value=None):
        ensure_provider_credentials("openai")

def test_ensure_provider_base_url():
    with mock.patch("openwiki_py.agent.runtime.providerRequiresBaseUrl", return_value=True):
        with mock.patch("openwiki_py.agent.runtime.resolveProviderBaseUrl", return_value=None):
            with mock.patch("openwiki_py.agent.runtime.getProviderBaseUrlEnvKey", return_value="OPENAI_BASE_URL"):
                with mock.patch("openwiki_py.agent.runtime.getProviderLabel", return_value="OpenAI"):
                    with pytest.raises(ValueError) as excinfo:
                        ensure_provider_base_url("openai")
                    assert "OPENAI_BASE_URL is required to run OpenWiki with OpenAI" in str(excinfo.value)

def test_ensure_provider_secret_key():
    with mock.patch("openwiki_py.agent.runtime.providerRequiresSecretKey", return_value=True):
        with mock.patch("openwiki_py.agent.runtime.getProviderSecretKeyEnvKey", return_value="AWS_SECRET_ACCESS_KEY"):
            with mock.patch.dict(os.environ, {}, clear=True):
                with mock.patch("openwiki_py.agent.runtime.getProviderLabel", return_value="AWS"):
                    with pytest.raises(ValueError) as excinfo:
                        ensure_provider_secret_key("aws")
                    assert "AWS_SECRET_ACCESS_KEY is required to run OpenWiki with AWS" in str(excinfo.value)

def test_ensure_provider_region():
    with mock.patch("openwiki_py.agent.runtime.providerRequiresRegion", return_value=True):
        with mock.patch("openwiki_py.agent.runtime.resolveProviderRegion", return_value=None):
            with mock.patch("openwiki_py.agent.runtime.getProviderRegionEnvKey", return_value="AWS_REGION"):
                with mock.patch("openwiki_py.agent.runtime.getProviderLabel", return_value="AWS"):
                    with pytest.raises(ValueError) as excinfo:
                        ensure_provider_region("aws")
                    assert "AWS_REGION is required to run OpenWiki with AWS" in str(excinfo.value)

def test_resolve_model_id():
    options = OpenWikiRunOptions(modelId="custom-model")
    assert resolve_model_id(options, "openai") == "custom-model"

    # Fallback to env
    options_env = OpenWikiRunOptions(modelId=None)
    with mock.patch.dict(os.environ, {"OPENWIKI_MODEL_ID": "env-model"}):
        assert resolve_model_id(options_env, "openai") == "env-model"
