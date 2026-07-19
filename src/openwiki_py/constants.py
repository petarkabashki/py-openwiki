import os
import re
from typing import Dict, List, Optional, Literal, Mapping, cast

OPEN_WIKI_DIR = "openwiki"
UPDATE_METADATA_PATH = f"{OPEN_WIKI_DIR}/.last-update.json"

BASETEN_API_KEY_ENV_KEY = "BASETEN_API_KEY"
FIREWORKS_API_KEY_ENV_KEY = "FIREWORKS_API_KEY"
NEBIUS_API_KEY_ENV_KEY = "NEBIUS_API_KEY"
NVIDIA_API_KEY_ENV_KEY = "NVIDIA_API_KEY"
OPENAI_API_KEY_ENV_KEY = "OPENAI_API_KEY"
OPENAI_COMPATIBLE_API_KEY_ENV_KEY = "OPENAI_COMPATIBLE_API_KEY"
OPENAI_COMPATIBLE_BASE_URL_ENV_KEY = "OPENAI_COMPATIBLE_BASE_URL"
OPENAI_CHATGPT_ACCESS_TOKEN_ENV_KEY = "OPENAI_CHATGPT_ACCESS_TOKEN"
OPENAI_CHATGPT_REFRESH_TOKEN_ENV_KEY = "OPENAI_CHATGPT_REFRESH_TOKEN"
OPENAI_CHATGPT_EXPIRES_AT_ENV_KEY = "OPENAI_CHATGPT_EXPIRES_AT"
OPENAI_CHATGPT_ACCOUNT_ID_ENV_KEY = "OPENAI_CHATGPT_ACCOUNT_ID"
OPENAI_CHATGPT_EMAIL_ENV_KEY = "OPENAI_CHATGPT_EMAIL"
OPENAI_CHATGPT_PLAN_ENV_KEY = "OPENAI_CHATGPT_PLAN"
ANTHROPIC_API_KEY_ENV_KEY = "ANTHROPIC_API_KEY"
ANTHROPIC_BASE_URL_ENV_KEY = "ANTHROPIC_BASE_URL"
OPENROUTER_API_KEY_ENV_KEY = "OPENROUTER_API_KEY"
BEDROCK_AWS_ACCESS_KEY_ID_ENV_KEY = "BEDROCK_AWS_ACCESS_KEY_ID"
BEDROCK_AWS_SECRET_ACCESS_KEY_ENV_KEY = "BEDROCK_AWS_SECRET_ACCESS_KEY"
BEDROCK_AWS_REGION_ENV_KEY = "BEDROCK_AWS_REGION"
GEMINI_API_KEY_ENV_KEY = "GEMINI_API_KEY"
GOOGLE_CLOUD_PROJECT_ENV_KEY = "GOOGLE_CLOUD_PROJECT"
GOOGLE_CLOUD_LOCATION_ENV_KEY = "GOOGLE_CLOUD_LOCATION"
GOOGLE_APPLICATION_CREDENTIALS_ENV_KEY = "GOOGLE_APPLICATION_CREDENTIALS"
DEFAULT_VERTEX_LOCATION = "global"
OPENWIKI_PROVIDER_ENV_KEY = "OPENWIKI_PROVIDER"
OPENWIKI_MODEL_ID_ENV_KEY = "OPENWIKI_MODEL_ID"
NEBIUS_BASE_URL = "https://api.tokenfactory.nebius.com/v1/"
OPENWIKI_PROVIDER_RETRY_ATTEMPTS_ENV_KEY = "OPENWIKI_PROVIDER_RETRY_ATTEMPTS"
DEFAULT_PROVIDER_RETRY_ATTEMPTS = 3

OPENWIKI_GOOGLE_ACCESS_TOKEN_ENV_KEY = "OPENWIKI_GOOGLE_ACCESS_TOKEN"
OPENWIKI_GOOGLE_CLIENT_ID_ENV_KEY = "OPENWIKI_GOOGLE_CLIENT_ID"
OPENWIKI_GOOGLE_CLIENT_SECRET_ENV_KEY = "OPENWIKI_GOOGLE_CLIENT_SECRET"
OPENWIKI_GOOGLE_REFRESH_TOKEN_ENV_KEY = "OPENWIKI_GOOGLE_REFRESH_TOKEN"
OPENWIKI_GMAIL_ACCESS_TOKEN_ENV_KEY = "OPENWIKI_GMAIL_ACCESS_TOKEN"
OPENWIKI_GMAIL_REFRESH_TOKEN_ENV_KEY = "OPENWIKI_GMAIL_REFRESH_TOKEN"
OPENWIKI_NOTION_MCP_ACCESS_TOKEN_ENV_KEY = "OPENWIKI_NOTION_MCP_ACCESS_TOKEN"
OPENWIKI_NOTION_MCP_CLIENT_ID_ENV_KEY = "OPENWIKI_NOTION_MCP_CLIENT_ID"
OPENWIKI_NOTION_MCP_REFRESH_TOKEN_ENV_KEY = "OPENWIKI_NOTION_MCP_REFRESH_TOKEN"
OPENWIKI_NOTION_TOKEN_ENV_KEY = "OPENWIKI_NOTION_TOKEN"
OPENWIKI_SLACK_BOT_TOKEN_ENV_KEY = "OPENWIKI_SLACK_BOT_TOKEN"
OPENWIKI_SLACK_CLIENT_ID_ENV_KEY = "OPENWIKI_SLACK_CLIENT_ID"
OPENWIKI_SLACK_CLIENT_SECRET_ENV_KEY = "OPENWIKI_SLACK_CLIENT_SECRET"
OPENWIKI_SLACK_USER_TOKEN_ENV_KEY = "OPENWIKI_SLACK_USER_TOKEN"
OPENWIKI_X_ACCESS_TOKEN_ENV_KEY = "OPENWIKI_X_ACCESS_TOKEN"
OPENWIKI_X_CLIENT_ID_ENV_KEY = "OPENWIKI_X_CLIENT_ID"
OPENWIKI_X_CLIENT_SECRET_ENV_KEY = "OPENWIKI_X_CLIENT_SECRET"
OPENWIKI_X_REFRESH_TOKEN_ENV_KEY = "OPENWIKI_X_REFRESH_TOKEN"
OPENWIKI_TAVILY_API_KEY_ENV_KEY = "TAVILY_API_KEY"
OpenWikiProvider = Literal[
    "anthropic",
    "baseten",
    "bedrock",
    "fireworks",
    "gemini",
    "gemini-enterprise",
    "nebius",
    "nvidia",
    "openai",
    "openai-chatgpt",
    "openai-compatible",
    "openrouter",
    "cliproxyapi",
]

ProviderAuthMethod = Literal["api-key", "oauth"]

DEFAULT_PROVIDER: OpenWikiProvider = "openai"
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
CLIPROXY_BASE_URL_ENV_KEY = "CLIPROXY_BASE_URL"

class ProviderModelOption:
    def __init__(self, id: str, label: str):
        self.id = id
        self.label = label

    def to_dict(self):
        return {"id": self.id, "label": self.label}

OPENAI_MODEL_OPTIONS = [
    ProviderModelOption("gpt-5.6-terra", "5.6 Terra"),
    ProviderModelOption("gpt-5.6-luna", "5.6 Luna"),
    ProviderModelOption("gpt-5.6-sol", "5.6 Sol"),
    ProviderModelOption("gpt-5.5", "5.5"),
    ProviderModelOption("gpt-5.4-mini", "5.4 mini"),
]

GEMINI_MODELS = [
    ProviderModelOption("gemini-3.5-flash", "Gemini 3.5 Flash"),
    ProviderModelOption("gemini-3.1-pro", "Gemini 3.1 Pro"),
    ProviderModelOption("gemini-3-flash", "Gemini 3 Flash"),
    ProviderModelOption("gemini-3.1-flash-lite", "Gemini 3.1 Flash-Lite"),
]

class ProviderConfig:
    def __init__(
        self,
        label: str,
        modelOptions: List[ProviderModelOption],
        apiKeyEnvKey: Optional[str] = None,
        authMethod: ProviderAuthMethod = "api-key",
        baseURL: Optional[str] = None,
        baseUrlEnvKey: Optional[str] = None,
        requiresBaseUrl: bool = False,
        projectEnvKey: Optional[str] = None,
        locationEnvKey: Optional[str] = None,
        defaultLocation: Optional[str] = None,
        secretKeyEnvKey: Optional[str] = None,
        regionEnvKey: Optional[str] = None,
        requiresRegion: bool = False,
    ):
        self.label = label
        self.modelOptions = modelOptions
        self.apiKeyEnvKey = apiKeyEnvKey
        self.authMethod = authMethod
        self.baseURL = baseURL
        self.baseUrlEnvKey = baseUrlEnvKey
        self.requiresBaseUrl = requiresBaseUrl
        self.projectEnvKey = projectEnvKey
        self.locationEnvKey = locationEnvKey
        self.defaultLocation = defaultLocation
        self.secretKeyEnvKey = secretKeyEnvKey
        self.regionEnvKey = regionEnvKey
        self.requiresRegion = requiresRegion

SELECTABLE_OPENWIKI_PROVIDERS = [
    "openai",
    "openai-chatgpt",
    "anthropic",
    "gemini",
    "gemini-enterprise",
    "openrouter",
    "cliproxyapi",
    "openai-compatible",
    "bedrock",
    "fireworks",
    "baseten",
    "nebius",
    "nvidia",
]

PROVIDER_CONFIGS: Dict[OpenWikiProvider, ProviderConfig] = {
    "baseten": ProviderConfig(
        apiKeyEnvKey=BASETEN_API_KEY_ENV_KEY,
        baseURL="https://inference.baseten.co/v1",
        label="Baseten",
        modelOptions=[
            ProviderModelOption("zai-org/GLM-5.2", "GLM 5.2"),
            ProviderModelOption("moonshotai/Kimi-K2.7-Code", "Kimi K2.7 Code"),
        ],
    ),
    "bedrock": ProviderConfig(
        apiKeyEnvKey=BEDROCK_AWS_ACCESS_KEY_ID_ENV_KEY,
        label="AWS Bedrock",
        modelOptions=[],
        secretKeyEnvKey=BEDROCK_AWS_SECRET_ACCESS_KEY_ENV_KEY,
        regionEnvKey=BEDROCK_AWS_REGION_ENV_KEY,
        requiresRegion=True,
    ),
    "fireworks": ProviderConfig(
        apiKeyEnvKey=FIREWORKS_API_KEY_ENV_KEY,
        baseURL="https://api.fireworks.ai/inference/v1",
        label="Fireworks",
        modelOptions=[
            ProviderModelOption("accounts/fireworks/models/glm-5p2", "GLM 5.2"),
            ProviderModelOption("accounts/fireworks/models/kimi-k2p7-code", "Kimi K2.7 Code"),
        ],
    ),
    "nebius": ProviderConfig(
        apiKeyEnvKey=NEBIUS_API_KEY_ENV_KEY,
        baseURL=NEBIUS_BASE_URL,
        label="Nebius Token Factory",
        modelOptions=[ProviderModelOption("moonshotai/Kimi-K2.6", "Kimi K2.6")],
    ),
    "nvidia": ProviderConfig(
        apiKeyEnvKey=NVIDIA_API_KEY_ENV_KEY,
        baseURL="https://integrate.api.nvidia.com/v1",
        label="NVIDIA NIM",
        modelOptions=[
            ProviderModelOption("nvidia/nemotron-3-super-120b-a12b", "Nemotron 3 Super 120B A12B"),
            ProviderModelOption("nvidia/nemotron-3-ultra-550b-a55b", "Nemotron 3 Ultra 550B A55B"),
            ProviderModelOption("nvidia/nemotron-3-nano-omni-30b-a3b-reasoning", "Nemotron 3 Nano Omni 30B A3B"),
            ProviderModelOption("deepseek-ai/deepseek-v4-pro", "DeepSeek V4 Pro"),
            ProviderModelOption("openai/gpt-oss-120b", "GPT-OSS 120B"),
            ProviderModelOption("moonshotai/kimi-k2.6", "Kimi K2.6"),
        ],
    ),
    "openai": ProviderConfig(
        apiKeyEnvKey=OPENAI_API_KEY_ENV_KEY,
        label="OpenAI",
        modelOptions=OPENAI_MODEL_OPTIONS,
    ),
    "openai-chatgpt": ProviderConfig(
        apiKeyEnvKey=OPENAI_CHATGPT_ACCESS_TOKEN_ENV_KEY,
        authMethod="oauth",
        label="OpenAI (ChatGPT login)",
        modelOptions=OPENAI_MODEL_OPTIONS,
    ),
    "openai-compatible": ProviderConfig(
        apiKeyEnvKey=OPENAI_COMPATIBLE_API_KEY_ENV_KEY,
        baseUrlEnvKey=OPENAI_COMPATIBLE_BASE_URL_ENV_KEY,
        requiresBaseUrl=True,
        label="OpenAI-compatible",
        modelOptions=[],
    ),
    "anthropic": ProviderConfig(
        apiKeyEnvKey=ANTHROPIC_API_KEY_ENV_KEY,
        baseUrlEnvKey=ANTHROPIC_BASE_URL_ENV_KEY,
        label="Anthropic",
        modelOptions=[
            ProviderModelOption("claude-haiku-4-5", "Haiku"),
            ProviderModelOption("claude-sonnet-5", "Sonnet"),
            ProviderModelOption("claude-opus-4-8", "Opus"),
        ],
    ),
    "gemini": ProviderConfig(
        apiKeyEnvKey=GEMINI_API_KEY_ENV_KEY,
        label="Gemini (AI Studio)",
        modelOptions=GEMINI_MODELS,
    ),
    "gemini-enterprise": ProviderConfig(
        projectEnvKey=GOOGLE_CLOUD_PROJECT_ENV_KEY,
        locationEnvKey=GOOGLE_CLOUD_LOCATION_ENV_KEY,
        defaultLocation=DEFAULT_VERTEX_LOCATION,
        label="Gemini Enterprise (Vertex AI)",
        modelOptions=[
            *GEMINI_MODELS,
            ProviderModelOption("claude-haiku-4-5@20251001", "Claude Haiku"),
            ProviderModelOption("claude-sonnet-5", "Claude Sonnet"),
            ProviderModelOption("claude-opus-4-8", "Claude Opus"),
        ],
    ),
    "openrouter": ProviderConfig(
        apiKeyEnvKey=OPENROUTER_API_KEY_ENV_KEY,
        baseURL=OPENROUTER_BASE_URL,
        label="OpenRouter",
        modelOptions=[
            ProviderModelOption("z-ai/glm-5.2", "GLM 5.2"),
            ProviderModelOption("openrouter/fusion", "OpenRouter Fusion"),
            ProviderModelOption("moonshotai/kimi-k2.7-code", "Kimi K2.7 Code"),
            ProviderModelOption("anthropic/claude-opus-4-8", "Claude Opus"),
            ProviderModelOption("anthropic/claude-sonnet-5", "Claude Sonnet"),
            ProviderModelOption("openai/gpt-5.4-mini", "GPT 5.4 mini"),
            ProviderModelOption("openai/gpt-5.5", "GPT 5.5"),
        ],
    ),
    "cliproxyapi": ProviderConfig(
        baseUrlEnvKey=CLIPROXY_BASE_URL_ENV_KEY,
        requiresBaseUrl=True,
        label="Cliproxy API",
        modelOptions=[],
    ),
}

DEFAULT_MODEL_ID = PROVIDER_CONFIGS[DEFAULT_PROVIDER].modelOptions[0].id if PROVIDER_CONFIGS[DEFAULT_PROVIDER].modelOptions else "gpt-5.6-terra"
SUGGESTED_MODEL_IDS = [model.id for model in PROVIDER_CONFIGS[DEFAULT_PROVIDER].modelOptions]

def getProviderConfig(provider: OpenWikiProvider) -> ProviderConfig:
    return PROVIDER_CONFIGS[provider]

def getProviderLabel(provider: OpenWikiProvider) -> str:
    return getProviderConfig(provider).label

def getProviderApiKeyEnvKey(provider: OpenWikiProvider) -> Optional[str]:
    return getProviderConfig(provider).apiKeyEnvKey

def getProviderAuthMethod(provider: OpenWikiProvider) -> ProviderAuthMethod:
    return getProviderConfig(provider).authMethod

def providerUsesOAuth(provider: OpenWikiProvider) -> bool:
    return getProviderAuthMethod(provider) == "oauth"

def providerRequiresApiKey(provider: OpenWikiProvider) -> bool:
    return getProviderConfig(provider).apiKeyEnvKey is not None

def getProviderProjectEnvKey(provider: OpenWikiProvider) -> Optional[str]:
    return getProviderConfig(provider).projectEnvKey

def getProviderLocationEnvKey(provider: OpenWikiProvider) -> Optional[str]:
    return getProviderConfig(provider).locationEnvKey

def getMissingProviderEnvKey(
    provider: OpenWikiProvider,
    env: Mapping[str, str] = os.environ,
) -> Optional[str]:
    config = getProviderConfig(provider)
    if config.apiKeyEnvKey and not env.get(config.apiKeyEnvKey):
        return config.apiKeyEnvKey
    if config.projectEnvKey and not env.get(config.projectEnvKey):
        return config.projectEnvKey
    return None

def resolveProviderLocation(
    provider: OpenWikiProvider,
    env: Mapping[str, str] = os.environ,
) -> Optional[str]:
    config = getProviderConfig(provider)
    override = env.get(config.locationEnvKey) if config.locationEnvKey else None
    trimmed_override = override.strip() if override else None
    if trimmed_override:
        return trimmed_override
    return config.defaultLocation

def getProviderCredentialHint(provider: OpenWikiProvider) -> Optional[str]:
    if provider == "gemini-enterprise":
        return (
            "Authenticate to Google Cloud with Application Default Credentials "
            "(gcloud auth application-default login) or set "
            f"{GOOGLE_APPLICATION_CREDENTIALS_ENV_KEY} to a service account key file."
        )
    return None

def resolveProviderBaseUrl(
    provider: OpenWikiProvider,
    env: Mapping[str, str] = os.environ,
) -> Optional[str]:
    config = getProviderConfig(provider)
    override = env.get(config.baseUrlEnvKey) if config.baseUrlEnvKey else None
    trimmed_override = override.strip() if override else None
    if trimmed_override:
        return trimmed_override
    return config.baseURL

def getProviderBaseUrlEnvKey(provider: OpenWikiProvider) -> Optional[str]:
    return getProviderConfig(provider).baseUrlEnvKey

def providerRequiresBaseUrl(provider: OpenWikiProvider) -> bool:
    return getProviderConfig(provider).requiresBaseUrl is True

def getProviderSecretKeyEnvKey(provider: OpenWikiProvider) -> Optional[str]:
    return getProviderConfig(provider).secretKeyEnvKey

def providerRequiresSecretKey(provider: OpenWikiProvider) -> bool:
    return getProviderConfig(provider).secretKeyEnvKey is not None

def getProviderRegionEnvKey(provider: OpenWikiProvider) -> Optional[str]:
    return getProviderConfig(provider).regionEnvKey

def providerRequiresRegion(provider: OpenWikiProvider) -> bool:
    return getProviderConfig(provider).requiresRegion is True

def resolveProviderRegion(
    provider: OpenWikiProvider,
    env: Mapping[str, str] = os.environ,
) -> Optional[str]:
    region_env_key = getProviderRegionEnvKey(provider)
    val = env.get(region_env_key) if region_env_key else None
    region = val.strip() if val else None
    return region if region else None

def isValidBaseUrl(value: str) -> bool:
    trimmed = value.strip()
    if len(trimmed) == 0:
        return False
    from urllib.parse import urlparse
    try:
        url = urlparse(trimmed)
        return url.scheme in ("http", "https") and bool(url.netloc)
    except Exception:
        return False

def getProviderModelOptions(provider: OpenWikiProvider) -> List[ProviderModelOption]:
    return getProviderConfig(provider).modelOptions

def getDefaultModelId(provider: OpenWikiProvider) -> str:
    options = getProviderModelOptions(provider)
    return options[0].id if options else DEFAULT_MODEL_ID

def normalizeProvider(value: Optional[str]) -> Optional[OpenWikiProvider]:
    if value is None:
        return None
    provider = value.strip().lower()
    return cast(OpenWikiProvider, provider) if isValidProvider(provider) else None

def isValidProvider(value: str) -> bool:
    return value in PROVIDER_CONFIGS

def resolveConfiguredProvider(
    env: Mapping[str, str] = os.environ,
) -> OpenWikiProvider:
    configured = normalizeProvider(env.get(OPENWIKI_PROVIDER_ENV_KEY))
    if configured:
        return configured
    if env.get(OPENAI_API_KEY_ENV_KEY):
        return "openai"
    if env.get(OPENAI_COMPATIBLE_API_KEY_ENV_KEY):
        return "openai-compatible"
    if env.get(OPENROUTER_API_KEY_ENV_KEY):
        return "openrouter"
    if env.get(ANTHROPIC_API_KEY_ENV_KEY):
        return "anthropic"
    if env.get(BASETEN_API_KEY_ENV_KEY):
        return "baseten"
    if env.get(FIREWORKS_API_KEY_ENV_KEY):
        return "fireworks"
    if env.get(NEBIUS_API_KEY_ENV_KEY):
        return "nebius"
    if env.get(NVIDIA_API_KEY_ENV_KEY):
        return "nvidia"
    if env.get(BEDROCK_AWS_ACCESS_KEY_ID_ENV_KEY):
        return "bedrock"
    return DEFAULT_PROVIDER

def resolveProviderRetryAttempts(
    env: Mapping[str, str] = os.environ,
) -> int:
    raw_retry = env.get(OPENWIKI_PROVIDER_RETRY_ATTEMPTS_ENV_KEY)
    if raw_retry is None:
        return DEFAULT_PROVIDER_RETRY_ATTEMPTS
    retry_str = raw_retry.strip()
    if not re.match(r"^[1-9]\d*$", retry_str):
        raise ValueError(
            f"Invalid {OPENWIKI_PROVIDER_RETRY_ATTEMPTS_ENV_KEY}. Expected a positive integer."
        )
    try:
        parsed = int(retry_str)
        return parsed
    except Exception:
        raise ValueError(
            f"Invalid {OPENWIKI_PROVIDER_RETRY_ATTEMPTS_ENV_KEY}. Expected a positive integer."
        )

def normalizeModelId(value: str) -> str:
    return value.strip()

def isValidModelId(value: str) -> bool:
    model_id = normalizeModelId(value)
    if not (0 < len(model_id) <= 120):
        return False
    if "://" in model_id:
        return False
    return bool(re.match(r"^[A-Za-z0-9][A-Za-z0-9._:/@+-]*$", model_id))

OPENWIKI_VERSION = "0.2.0"
