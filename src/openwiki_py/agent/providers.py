import os
from typing import Any, Optional, cast
from langchain_openai import ChatOpenAI
from langchain_anthropic import ChatAnthropic
from openwiki_py.constants import (
    OpenWikiProvider,
    getProviderApiKeyEnvKey,
    resolveProviderBaseUrl,
    OPENROUTER_BASE_URL,
)

def get_provider_api_key(provider: OpenWikiProvider) -> Optional[str]:
    env_key = getProviderApiKeyEnvKey(provider)
    return os.environ.get(env_key) if env_key else None

def create_model(
    provider: OpenWikiProvider,
    model_id: str,
    provider_retry_attempts: int,
) -> Any:
    api_key = get_provider_api_key(provider)
    base_url = resolveProviderBaseUrl(provider)

    if provider == "openai":
        return ChatOpenAI(
            api_key=cast(Any, api_key),
            base_url=base_url,
            model=model_id,
            max_retries=provider_retry_attempts,
        )

    elif provider == "openrouter":
        return ChatOpenAI(
            api_key=cast(Any, api_key),
            base_url=base_url or OPENROUTER_BASE_URL,
            model=model_id,
            max_retries=provider_retry_attempts,
            default_headers={
                "HTTP-Referer": "https://github.com/langchain-ai/openwiki",
                "X-Title": "OpenWiki",
            },
        )

    elif provider == "anthropic":
        kwargs = {
            "model": model_id,
            "anthropic_api_key": cast(Any, api_key),
            "max_retries": provider_retry_attempts,
        }
        if base_url:
            kwargs["anthropic_api_url"] = base_url
        return ChatAnthropic(**kwargs)

    elif provider == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI
        return ChatGoogleGenerativeAI(
            model=model_id,
            google_api_key=api_key,
            max_retries=provider_retry_attempts,
        )

    elif provider == "gemini-enterprise":
        try:
            from langchain_google_vertexai import ChatVertexAI  # type: ignore[import-not-found]
        except ImportError:
            raise ImportError(
                "langchain-google-vertexai is required to run the gemini-enterprise provider. "
                "Please install it using: pip install langchain-google-vertexai"
            )
        from openwiki_py.constants import (
            GOOGLE_CLOUD_PROJECT_ENV_KEY,
            GOOGLE_CLOUD_LOCATION_ENV_KEY,
            DEFAULT_VERTEX_LOCATION,
        )
        project_id = os.environ.get(GOOGLE_CLOUD_PROJECT_ENV_KEY)
        if not project_id:
            raise ValueError(
                f"{GOOGLE_CLOUD_PROJECT_ENV_KEY} is required for the gemini-enterprise provider."
            )
        location = os.environ.get(GOOGLE_CLOUD_LOCATION_ENV_KEY) or DEFAULT_VERTEX_LOCATION
        
        # Clean model ID (strip publishers/google/models/ path prefix if present)
        model_name = model_id
        if "models/" in model_name:
            model_name = model_name.split("models/")[-1]
            
        return ChatVertexAI(
            model_name=model_name,
            project=project_id,
            location=location,
            max_retries=provider_retry_attempts,
        )

    elif provider == "bedrock":
        from langchain_aws import ChatBedrock
        from openwiki_py.constants import (
            BEDROCK_AWS_ACCESS_KEY_ID_ENV_KEY,
            BEDROCK_AWS_SECRET_ACCESS_KEY_ENV_KEY,
            BEDROCK_AWS_REGION_ENV_KEY,
        )
        aws_access_key_id = os.environ.get(BEDROCK_AWS_ACCESS_KEY_ID_ENV_KEY)
        aws_secret_access_key = os.environ.get(BEDROCK_AWS_SECRET_ACCESS_KEY_ENV_KEY)
        region_name = os.environ.get(BEDROCK_AWS_REGION_ENV_KEY)

        # Fallback to standard AWS env vars if specific bedrock keys are not set
        if not aws_access_key_id:
            aws_access_key_id = os.environ.get("AWS_ACCESS_KEY_ID")
        if not aws_secret_access_key:
            aws_secret_access_key = os.environ.get("AWS_SECRET_ACCESS_KEY")
        if not region_name:
            region_name = os.environ.get("AWS_DEFAULT_REGION") or os.environ.get("AWS_REGION")

        return ChatBedrock(
            model_id=model_id,  # type: ignore[call-arg]
            aws_access_key_id=aws_access_key_id,  # type: ignore[arg-type]
            aws_secret_access_key=aws_secret_access_key,  # type: ignore[arg-type]
            region_name=region_name,  # type: ignore[call-arg]
        )

    elif provider in (
        "openai-compatible",
        "baseten",
        "fireworks",
        "nebius",
        "nvidia",
        "cliproxyapi",
    ):
        return ChatOpenAI(
            api_key=cast(Any, api_key),
            base_url=base_url,
            model=model_id,
            max_retries=provider_retry_attempts,
        )

    raise NotImplementedError(f"Provider {provider} is not supported in the current milestone.")
