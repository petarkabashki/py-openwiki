import pytest
from openwiki_py.constants import (
    DEFAULT_MODEL_ID,
    DEFAULT_PROVIDER_RETRY_ATTEMPTS,
    DEFAULT_PROVIDER,
    DEFAULT_VERTEX_LOCATION,
    getDefaultModelId,
    getMissingProviderEnvKey,
    getProviderApiKeyEnvKey,
    getProviderModelOptions,
    getProviderRegionEnvKey,
    getProviderSecretKeyEnvKey,
    isValidBaseUrl,
    isValidModelId,
    isValidProvider,
    NEBIUS_BASE_URL,
    normalizeModelId,
    normalizeProvider,
    providerRequiresApiKey,
    providerRequiresRegion,
    providerRequiresSecretKey,
    resolveConfiguredProvider,
    resolveProviderBaseUrl,
    resolveProviderLocation,
    resolveProviderRegion,
    resolveProviderRetryAttempts,
)

def test_is_valid_model_id_accepts_normal():
    assert isValidModelId("claude-opus-4-8") is True
    assert isValidModelId("z-ai/glm-5.2") is True
    assert isValidModelId("accounts/fireworks/models/glm-5p2") is True
    assert isValidModelId("gpt-5.4-mini") is True
    assert isValidModelId("nvidia/nemotron-3-super-120b-a12b") is True

def test_is_valid_model_id_rejects_invalid():
    assert isValidModelId("") is False
    assert isValidModelId("   ") is False
    assert isValidModelId("a" * 121) is False
    assert isValidModelId("a" * 120) is True

def test_is_valid_model_id_rejects_scheme():
    assert isValidModelId("http://evil.example/model") is False

def test_is_valid_model_id_accepts_versioned():
    assert isValidModelId("claude-haiku-4-5@20251001") is True

def test_is_valid_model_id_rejects_leading_non_alphanumeric():
    assert isValidModelId("-leading-dash") is False
    assert isValidModelId("/leading-slash") is False
    assert isValidModelId("@leading-at") is False

def test_normalize_model_id_trims():
    assert normalizeModelId("  claude-opus-4-8  ") == "claude-opus-4-8"


def test_normalize_provider_validates():
    assert normalizeProvider("  Anthropic ") == "anthropic"
    assert normalizeProvider("OPENROUTER") == "openrouter"
    assert normalizeProvider(" Nebius ") == "nebius"
    assert normalizeProvider(" Gemini-Enterprise ") == "gemini-enterprise"

def test_normalize_provider_returns_none():
    assert normalizeProvider("bogus") is None
    assert normalizeProvider(None) is None

def test_is_valid_provider():
    assert isValidProvider("anthropic") is True
    assert isValidProvider("nebius") is True
    assert isValidProvider("openai-compatible") is True
    assert isValidProvider("nvidia") is True
    assert isValidProvider("gemini") is True
    assert isValidProvider("gemini-enterprise") is True
    assert isValidProvider("nope") is False


def test_resolve_configured_provider_honors_explicit():
    assert resolveConfiguredProvider({"OPENWIKI_PROVIDER": "anthropic"}) == "anthropic"

def test_resolve_configured_provider_honors_explicit_gemini():
    assert resolveConfiguredProvider({"OPENWIKI_PROVIDER": "gemini"}) == "gemini"
    assert resolveConfiguredProvider({"OPENWIKI_PROVIDER": "gemini-enterprise"}) == "gemini-enterprise"

def test_resolve_configured_provider_does_not_autoselect_gemini_from_key():
    assert resolveConfiguredProvider({"GEMINI_API_KEY": "x"}) == DEFAULT_PROVIDER

def test_resolve_configured_provider_falls_back_to_openrouter():
    assert resolveConfiguredProvider({"OPENROUTER_API_KEY": "x"}) == "openrouter"

def test_resolve_configured_provider_falls_back_to_nvidia():
    assert resolveConfiguredProvider({"NVIDIA_API_KEY": "x"}) == "nvidia"

def test_resolve_configured_provider_falls_back_to_bedrock():
    assert resolveConfiguredProvider({"BEDROCK_AWS_ACCESS_KEY_ID": "x"}) == "bedrock"

def test_resolve_configured_provider_falls_back_to_default():
    assert resolveConfiguredProvider({}) == DEFAULT_PROVIDER

def test_resolve_configured_provider_ignores_invalid():
    assert resolveConfiguredProvider({"OPENWIKI_PROVIDER": "bogus"}) == DEFAULT_PROVIDER


def test_resolve_provider_base_url_default():
    assert resolveProviderBaseUrl("openrouter", {}) == "https://openrouter.ai/api/v1"
    assert resolveProviderBaseUrl("nebius", {}) == NEBIUS_BASE_URL
    assert resolveProviderBaseUrl("nvidia", {}) == "https://integrate.api.nvidia.com/v1"

def test_resolve_provider_base_url_override():
    assert resolveProviderBaseUrl(
        "anthropic", {"ANTHROPIC_BASE_URL": "https://gateway.example/anthropic"}
    ) == "https://gateway.example/anthropic"

def test_resolve_provider_base_url_ignores_whitespace():
    assert resolveProviderBaseUrl("anthropic", {"ANTHROPIC_BASE_URL": "   "}) is None

def test_resolve_provider_base_url_undefined():
    assert resolveProviderBaseUrl("openai", {}) is None


def test_resolve_provider_retry_attempts_default():
    assert resolveProviderRetryAttempts({}) == DEFAULT_PROVIDER_RETRY_ATTEMPTS

def test_resolve_provider_retry_attempts_accepts_positive():
    assert resolveProviderRetryAttempts({"OPENWIKI_PROVIDER_RETRY_ATTEMPTS": "1"}) == 1
    assert resolveProviderRetryAttempts({"OPENWIKI_PROVIDER_RETRY_ATTEMPTS": " 3 "}) == 3

def test_resolve_provider_retry_attempts_rejects_invalid():
    for val in ["", "   ", "0", "-1", "1.5", "abc", "1e2"]:
        with pytest.raises(ValueError, match="OPENWIKI_PROVIDER_RETRY_ATTEMPTS"):
            resolveProviderRetryAttempts({"OPENWIKI_PROVIDER_RETRY_ATTEMPTS": val})


def test_is_valid_base_url():
    assert isValidBaseUrl("https://api.example.com/v1") is True
    assert isValidBaseUrl("http://localhost:8080") is True

def test_is_valid_base_url_rejects():
    assert isValidBaseUrl("") is False
    assert isValidBaseUrl("   ") is False
    assert isValidBaseUrl("not a url") is False
    assert isValidBaseUrl("ftp://example.com") is False


def test_get_provider_model_options():
    options = getProviderModelOptions("openai")
    ids = [opt.id for opt in options]
    assert ids == ["gpt-5.6-terra", "gpt-5.6-luna", "gpt-5.6-sol", "gpt-5.5", "gpt-5.4-mini"]


def test_bedrock_requires_secret_and_region():
    assert providerRequiresSecretKey("bedrock") is True
    assert providerRequiresRegion("bedrock") is True
    assert providerRequiresSecretKey("anthropic") is False
    assert providerRequiresRegion("anthropic") is False

def test_bedrock_exposes_env_keys():
    assert getProviderSecretKeyEnvKey("bedrock") == "BEDROCK_AWS_SECRET_ACCESS_KEY"
    assert getProviderRegionEnvKey("bedrock") == "BEDROCK_AWS_REGION"

def test_bedrock_resolve_region():
    assert resolveProviderRegion("bedrock", {"BEDROCK_AWS_REGION": " us-east-1 "}) == "us-east-1"
    assert resolveProviderRegion("bedrock", {}) is None

def test_bedrock_no_presets():
    assert getProviderModelOptions("bedrock") == []


def test_provider_requires_api_key():
    assert providerRequiresApiKey("gemini-enterprise") is False
    assert getProviderApiKeyEnvKey("gemini-enterprise") is None
    assert providerRequiresApiKey("anthropic") is True
    assert providerRequiresApiKey("openrouter") is True
    assert getProviderApiKeyEnvKey("anthropic") == "ANTHROPIC_API_KEY"


def test_get_missing_provider_env_key():
    assert getMissingProviderEnvKey("anthropic", {}) == "ANTHROPIC_API_KEY"
    assert getMissingProviderEnvKey("anthropic", {"ANTHROPIC_API_KEY": "k"}) is None

def test_get_missing_provider_env_key_enterprise():
    assert getMissingProviderEnvKey("gemini-enterprise", {}) == "GOOGLE_CLOUD_PROJECT"
    assert getMissingProviderEnvKey("gemini-enterprise", {"GOOGLE_CLOUD_PROJECT": "proj"}) is None

def test_get_missing_provider_env_key_enterprise_location_optional():
    assert getMissingProviderEnvKey("gemini-enterprise", {"GOOGLE_CLOUD_PROJECT": "proj", "GOOGLE_CLOUD_LOCATION": None}) is None


def test_resolve_provider_location():
    assert resolveProviderLocation("gemini-enterprise", {}) == DEFAULT_VERTEX_LOCATION
    assert resolveProviderLocation("gemini-enterprise", {"GOOGLE_CLOUD_LOCATION": " europe-west1 "}) == "europe-west1"
    assert resolveProviderLocation("gemini-enterprise", {"GOOGLE_CLOUD_LOCATION": "   "}) == DEFAULT_VERTEX_LOCATION
    assert resolveProviderLocation("openai", {}) is None


def test_get_default_model_id():
    assert getDefaultModelId("anthropic") == "claude-haiku-4-5"
    assert getDefaultModelId("nebius") == "moonshotai/Kimi-K2.6"
    assert getDefaultModelId("nvidia") == "nvidia/nemotron-3-super-120b-a12b"
    assert getDefaultModelId("gemini") == "gemini-3.5-flash"
    assert getDefaultModelId("gemini-enterprise") == "gemini-3.5-flash"
    assert getDefaultModelId(DEFAULT_PROVIDER) == DEFAULT_MODEL_ID

def test_get_default_model_id_compatible_fallback():
    assert getDefaultModelId("openai-compatible") == DEFAULT_MODEL_ID
