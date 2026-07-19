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
