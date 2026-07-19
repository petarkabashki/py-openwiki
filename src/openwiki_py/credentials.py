import os
from typing import List, Optional, Literal
from openwiki_py.constants import (
    OpenWikiProvider,
    resolveConfiguredProvider,
    normalizeProvider,
    OPENWIKI_PROVIDER_ENV_KEY,
    OPENWIKI_MODEL_ID_ENV_KEY,
    getMissingProviderEnvKey,
    providerRequiresSecretKey,
    getProviderSecretKeyEnvKey,
    providerRequiresBaseUrl,
    getProviderBaseUrlEnvKey,
    providerRequiresRegion,
    getProviderRegionEnvKey,
    getProviderProjectEnvKey,
    getProviderLocationEnvKey,
    providerUsesOAuth,
)
from openwiki_py.onboarding import (
    is_openwiki_onboarding_complete_sync,
    is_repository_code_onboarding_complete_sync,
)

PromptStep = Literal[
    "run-mode",
    "provider",
    "api-key",
    "oauth-login",
    "secret-key",
    "gcp-project",
    "gcp-location",
    "base-url",
    "region",
    "model",
    "langsmith",
    "code-repo-confirm",
]

def has_valid_configured_provider() -> bool:
    return normalizeProvider(os.environ.get(OPENWIKI_PROVIDER_ENV_KEY)) is not None

def credential_step(provider: OpenWikiProvider) -> PromptStep:
    if providerUsesOAuth(provider):
        return "oauth-login"
    if getProviderProjectEnvKey(provider):
        return "gcp-project"
    return "api-key"

def needs_credential_step(provider: OpenWikiProvider) -> bool:
    if providerUsesOAuth(provider):
        # Stored tokens check
        # We can implement stored token validation or check if token env is populated
        from openwiki_py.constants import getProviderApiKeyEnvKey
        env_key = getProviderApiKeyEnvKey(provider)
        return not os.environ.get(env_key) if env_key else True
    return getMissingProviderEnvKey(provider) is not None

def needs_credential_setup(
    model_id_override: Optional[str] = None,
    mode: str = "personal",
) -> bool:
    provider = resolveConfiguredProvider()

    # primary key check
    primary_missing = needs_credential_step(provider)

    # secret key check
    secret_missing = False
    if providerRequiresSecretKey(provider):
        sec_key = getProviderSecretKeyEnvKey(provider)
        secret_missing = not os.environ.get(sec_key) if sec_key else False

    # base url check
    url_missing = False
    if providerRequiresBaseUrl(provider):
        url_key = getProviderBaseUrlEnvKey(provider)
        url_missing = not os.environ.get(url_key) if url_key else False

    # region check
    region_missing = False
    if providerRequiresRegion(provider):
        reg_key = getProviderRegionEnvKey(provider)
        region_missing = not os.environ.get(reg_key) if reg_key else False

    needs_credentials = (
        not has_valid_configured_provider()
        or primary_missing
        or secret_missing
        or url_missing
        or region_missing
        or (model_id_override is None and os.environ.get(OPENWIKI_MODEL_ID_ENV_KEY) is None)
        or not os.environ.get("LANGSMITH_API_KEY")
    )

    if needs_credentials:
        return True

    if mode == "code":
        return not is_repository_code_onboarding_complete_sync(os.getcwd())
    else:
        return not is_openwiki_onboarding_complete_sync()

def ordered_setup_steps(
    provider: OpenWikiProvider,
    mode: str,
    allow_mode_selection: bool,
) -> List[PromptStep]:
    steps: List[PromptStep] = []

    if allow_mode_selection:
        steps.append("run-mode")

    steps.append("provider")

    primary = credential_step(provider)
    steps.append(primary)

    if providerRequiresSecretKey(provider):
        steps.append("secret-key")
    if getProviderProjectEnvKey(provider) and primary != "gcp-project":
        steps.append("gcp-project")
    if getProviderProjectEnvKey(provider) and getProviderLocationEnvKey(provider):
        steps.append("gcp-location")
    if providerRequiresBaseUrl(provider):
        steps.append("base-url")
    if providerRequiresRegion(provider):
        steps.append("region")

    steps.append("model")
    steps.append("langsmith")

    if mode == "code":
        steps.append("code-repo-confirm")

    return steps
