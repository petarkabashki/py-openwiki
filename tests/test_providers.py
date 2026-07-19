import os
from unittest import mock
from langchain_openai import ChatOpenAI
from langchain_anthropic import ChatAnthropic
from openwiki_py.agent.providers import create_model

def test_creates_openai_model():
    with mock.patch.dict(os.environ, {"OPENAI_API_KEY": "test-openai-key"}):
        model = create_model("openai", "gpt-4o", 3)
        assert isinstance(model, ChatOpenAI)
        assert model.model_name == "gpt-4o"
        assert model.max_retries == 3
        # In langchain-openai, openai_api_key can be retrieved or is a SecretStr
        assert model.openai_api_key.get_secret_value() == "test-openai-key"

def test_creates_openrouter_model():
    with mock.patch.dict(os.environ, {"OPENROUTER_API_KEY": "test-openrouter-key"}):
        model = create_model("openrouter", "meta-llama/llama-3", 2)
        assert isinstance(model, ChatOpenAI)
        assert model.model_name == "meta-llama/llama-3"
        assert model.max_retries == 2
        assert str(model.openai_api_base) == "https://openrouter.ai/api/v1"
        assert model.openai_api_key.get_secret_value() == "test-openrouter-key"
        assert model.default_headers == {
            "HTTP-Referer": "https://github.com/langchain-ai/openwiki",
            "X-Title": "OpenWiki",
        }

def test_creates_anthropic_model():
    with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "test-anthropic-key"}):
        model = create_model("anthropic", "claude-3-5-sonnet", 4)
        assert isinstance(model, ChatAnthropic)
        assert model.model == "claude-3-5-sonnet"
        assert model.max_retries == 4
        assert model.anthropic_api_key.get_secret_value() == "test-anthropic-key"

def test_creates_openai_compatible_fallback_model():
    with mock.patch.dict(os.environ, {"OPENAI_COMPATIBLE_API_KEY": "test-compat-key", "OPENAI_COMPATIBLE_BASE_URL": "http://localhost:8000/v1"}):
        model = create_model("openai-compatible", "local-llama", 1)
        assert isinstance(model, ChatOpenAI)
        assert model.model_name == "local-llama"
        assert model.max_retries == 1
        assert str(model.openai_api_base) == "http://localhost:8000/v1"
        assert model.openai_api_key.get_secret_value() == "test-compat-key"
