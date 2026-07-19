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

def test_creates_gemini_model():
    from langchain_google_genai import ChatGoogleGenerativeAI
    with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "test-gemini-key"}):
        model = create_model("gemini", "gemini-3.5-flash", 3)
        assert isinstance(model, ChatGoogleGenerativeAI)
        assert model.model == "gemini-3.5-flash"
        assert model.max_retries == 3
        assert model.google_api_key.get_secret_value() == "test-gemini-key"

def test_creates_bedrock_model():
    from langchain_aws import ChatBedrock
    env = {
        "BEDROCK_AWS_ACCESS_KEY_ID": "test-access-key",
        "BEDROCK_AWS_SECRET_ACCESS_KEY": "test-secret-key",
        "BEDROCK_AWS_REGION": "us-east-1",
    }
    with mock.patch.dict(os.environ, env):
        model = create_model("bedrock", "anthropic.claude-3-5-sonnet-20240620-v1:0", 1)
        assert isinstance(model, ChatBedrock)
        assert model.model_id == "anthropic.claude-3-5-sonnet-20240620-v1:0"
        assert model.aws_access_key_id.get_secret_value() == "test-access-key"
        assert model.aws_secret_access_key.get_secret_value() == "test-secret-key"
        assert model.region_name == "us-east-1"

def test_creates_gemini_enterprise_model():
    import sys
    from unittest.mock import MagicMock
    mock_vertex = MagicMock()
    mock_chat_vertex = MagicMock()
    mock_vertex.ChatVertexAI = mock_chat_vertex
    
    sys.modules["langchain_google_vertexai"] = mock_vertex
    try:
        env = {
            "GOOGLE_CLOUD_PROJECT": "test-project",
            "GOOGLE_CLOUD_LOCATION": "us-central1",
        }
        with mock.patch.dict(os.environ, env):
            model = create_model("gemini-enterprise", "publishers/google/models/gemini-1.5-pro", 4)
            assert model == mock_chat_vertex.return_value
            mock_chat_vertex.assert_called_once_with(
                model_name="gemini-1.5-pro",
                project="test-project",
                location="us-central1",
                max_retries=4,
            )
    finally:
        del sys.modules["langchain_google_vertexai"]

def test_creates_gemini_enterprise_model_missing_dep():
    import pytest
    with mock.patch.dict("sys.modules", {"langchain_google_vertexai": None}):
        env = {
            "GOOGLE_CLOUD_PROJECT": "test-project",
            "GOOGLE_CLOUD_LOCATION": "us-central1",
        }
        with mock.patch.dict(os.environ, env):
            with pytest.raises(ImportError) as exc_info:
                create_model("gemini-enterprise", "gemini-1.5-pro", 2)
            assert "langchain-google-vertexai is required" in str(exc_info.value)
