import os
from unittest import mock
from openwiki_py.credentials import needs_credential_setup, ordered_setup_steps

def test_needs_credential_setup_returns_true_on_invalid_provider():
    with mock.patch.dict(os.environ, {
        "OPENWIKI_PROVIDER": "invalid-provider-name",
        "OPENAI_API_KEY": "test-key",
        "LANGSMITH_API_KEY": "ls-key",
    }):
        assert needs_credential_setup() is True

def test_needs_credential_setup_returns_true_when_missing_key():
    with mock.patch.dict(os.environ, {
        "OPENWIKI_PROVIDER": "openai",
        "LANGSMITH_API_KEY": "ls-key",
    }, clear=True):
        assert needs_credential_setup() is True

def test_ordered_setup_steps_for_openai_personal():
    steps = ordered_setup_steps("openai", "personal", allow_mode_selection=True)
    assert steps == ["run-mode", "provider", "api-key", "model", "langsmith"]

def test_ordered_setup_steps_for_bedrock_code():
    steps = ordered_setup_steps("bedrock", "code", allow_mode_selection=False)
    assert steps == ["provider", "api-key", "secret-key", "region", "model", "langsmith", "code-repo-confirm"]
