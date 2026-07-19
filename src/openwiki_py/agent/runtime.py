import os
import hashlib
import time
import random
import contextlib
from pathlib import Path
from typing import Any, Optional, Union

from openwiki_py.agent.types import (
    OpenWikiCommand,
    OpenWikiRunOptions,
    OpenWikiRunResult,
    RunContext,
    TextEvent,
)
from openwiki_py.agent.providers import create_model
from openwiki_py.agent.skills import async_sync_bundled_skills, openwiki_skills_dir
from openwiki_py.agent.docs_only_backend import OpenWikiLocalShellBackend
from openwiki_py.agent.index_middleware import OpenWikiIndexMiddleware
from openwiki_py.agent.prompt import create_system_prompt, create_user_prompt
from openwiki_py.agent.stream_adapter import iter_openwiki_events
from openwiki_py.connectors.tools import create_openwiki_connector_tools
from openwiki_py.telemetry import classify_error, record_run_safe

from openwiki_py.constants import (
    OpenWikiProvider,
    getMissingProviderEnvKey,
    getProviderBaseUrlEnvKey,
    getProviderCredentialHint,
    getProviderLabel,
    getProviderModelOptions,
    getProviderRegionEnvKey,
    getProviderSecretKeyEnvKey,
    getDefaultModelId,
    normalizeModelId,
    providerRequiresBaseUrl,
    providerRequiresRegion,
    providerRequiresSecretKey,
    resolveConfiguredProvider,
    resolveProviderBaseUrl,
    resolveProviderRegion,
    resolveProviderRetryAttempts,
    OPENWIKI_MODEL_ID_ENV_KEY,
)
from openwiki_py.openwiki_home import (
    openwiki_local_wiki_dir,
)
from openwiki_py.env import load_openwiki_env

from openwiki_py.agent.utils import (
    should_check_update_noop,
    get_update_noop_status,
    create_run_context,
    persist_run_metadata_if_changed,
)

from deepagents import create_deep_agent, FilesystemPermission
from deepagents.backends import CompositeBackend, FilesystemBackend
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from langgraph.checkpoint.memory import InMemorySaver

def to_base36(num: int) -> str:
    chars = "0123456789abcdefghijklmnopqrstuvwxyz"
    if num == 0:
        return "0"
    result = []
    while num:
        num, rem = divmod(num, 36)
        result.append(chars[rem])
    return "".join(reversed(result))

def create_run_thread_id() -> str:
    now_ms = int(time.time() * 1000)
    rand_num = random.randint(0, 2**32 - 1)
    return f"{to_base36(now_ms)}-{to_base36(rand_num)[:8]}"

def create_thread_id(cwd: str, run_id: str) -> str:
    resolved_path = os.path.abspath(cwd)
    digest = hashlib.sha256(resolved_path.encode("utf-8")).hexdigest()
    return f"openwiki-{digest[:32]}-{run_id}"

def create_openwiki_thread_id(cwd: Optional[str] = None) -> str:
    if cwd is None:
        cwd = os.getcwd()
    return create_thread_id(cwd, create_run_thread_id())

def ensure_provider_credentials(provider: OpenWikiProvider) -> None:
    missing_env_key = getMissingProviderEnvKey(provider)
    if not missing_env_key:
        return
    hint = getProviderCredentialHint(provider)
    hint_str = f" {hint}" if hint else ""
    raise ValueError(
        f"{missing_env_key} is required to run OpenWiki with {getProviderLabel(provider)}.{hint_str}"
    )

def ensure_provider_base_url(provider: OpenWikiProvider) -> None:
    if not providerRequiresBaseUrl(provider):
        return
    if not resolveProviderBaseUrl(provider):
        base_url_env_key = getProviderBaseUrlEnvKey(provider) or "base URL"
        raise ValueError(
            f"{base_url_env_key} is required to run OpenWiki with {getProviderLabel(provider)}."
        )

def ensure_provider_secret_key(provider: OpenWikiProvider) -> None:
    if not providerRequiresSecretKey(provider):
        return
    secret_key_env_key = getProviderSecretKeyEnvKey(provider)
    if secret_key_env_key and not os.environ.get(secret_key_env_key):
        raise ValueError(
            f"{secret_key_env_key} is required to run OpenWiki with {getProviderLabel(provider)}."
        )

def ensure_provider_region(provider: OpenWikiProvider) -> None:
    if not providerRequiresRegion(provider):
        return
    if not resolveProviderRegion(provider):
        region_env_key = getProviderRegionEnvKey(provider) or "region"
        raise ValueError(
            f"{region_env_key} is required to run OpenWiki with {getProviderLabel(provider)}."
        )

def resolve_model_id(options: OpenWikiRunOptions, provider: OpenWikiProvider) -> str:
    configured_model_id = options.modelId or os.environ.get(OPENWIKI_MODEL_ID_ENV_KEY)
    if not configured_model_id and len(getProviderModelOptions(provider)) == 0:
        raise ValueError(
            f"{OPENWIKI_MODEL_ID_ENV_KEY} is required to run OpenWiki with {getProviderLabel(provider)}."
        )
    return normalizeModelId(configured_model_id or getDefaultModelId(provider))

def create_run_user_message(
    command: OpenWikiCommand,
    cwd: str,
    context: RunContext,
    options: OpenWikiRunOptions,
) -> str:
    if options.isFollowup and options.userMessage and options.userMessage.strip():
        return options.userMessage.strip()

    return create_user_prompt(
        command,
        context,
        options.userMessage,
        options.outputMode or "local-wiki",
    ).strip()

async def run_openwiki_agent(
    command: OpenWikiCommand,
    cwd: Optional[Union[str, Path]] = None,
    options: Optional[OpenWikiRunOptions] = None,
) -> OpenWikiRunResult:
    if options is None:
        options = OpenWikiRunOptions()

    if cwd is None:
        cwd = openwiki_local_wiki_dir
    else:
        cwd = Path(cwd)

    runtime_cwd = cwd if options.outputMode else openwiki_local_wiki_dir

    await load_openwiki_env()
    await async_sync_bundled_skills()

    provider: Optional[OpenWikiProvider] = None
    model_id: Optional[str] = None

    if command == "update" and should_check_update_noop(options.__dict__):
        noop_status = await get_update_noop_status(str(runtime_cwd))
        if noop_status.shouldSkip:
            message = "No repository changes detected since the last OpenWiki update; skipping agent run."
            if options.onEvent:
                options.onEvent(TextEvent(text=message, source="main"))
            
            provider = resolveConfiguredProvider()
            await record_run_safe(command, options, {
                "provider": provider,
                "outcome": "noop"
            })
            return OpenWikiRunResult(
                command=command,
                model=noop_status.model or "",
                skipped=True,
            )

    try:
        provider = resolveConfiguredProvider()
        ensure_provider_credentials(provider)
        ensure_provider_base_url(provider)
        ensure_provider_secret_key(provider)
        ensure_provider_region(provider)

        model_id = resolve_model_id(options, provider)
        provider_retry_attempts = resolveProviderRetryAttempts()

        result = await run_openwiki_agent_core(
            command,
            runtime_cwd,
            options,
            provider,
            model_id,
            provider_retry_attempts,
        )

        await record_run_safe(command, options, {
            "provider": provider,
            "outcome": "success",
        })

        return result
    except Exception as error:
        await record_run_safe(command, options, {
            "provider": provider,
            "outcome": "failure",
            "errorClass": classify_error(error),
        })
        raise error

async def run_openwiki_agent_core(
    command: OpenWikiCommand,
    cwd: Path,
    options: OpenWikiRunOptions,
    provider: OpenWikiProvider,
    model_id: str,
    provider_retry_attempts: int,
) -> OpenWikiRunResult:
    from openwiki_py.agent.utils import create_openwiki_content_snapshot
    output_mode = options.outputMode or "local-wiki"
    context = await create_run_context(command, str(cwd), output_mode)
    
    snapshot_before = None
    if command != "chat":
        snapshot_before = await create_openwiki_content_snapshot(str(cwd), output_mode)

    model = create_model(provider, model_id, provider_retry_attempts)
    
    thread_id = options.threadId
    if not thread_id:
        thread_id = create_openwiki_thread_id(str(cwd))

    if command == "chat":
        checkpointer_path = os.path.expanduser("~/.openwiki/openwiki-py.sqlite")
        os.makedirs(os.path.dirname(checkpointer_path), exist_ok=True)
        checkpointer_ctx: Any = AsyncSqliteSaver.from_conn_string(checkpointer_path)
    else:
        checkpointer_ctx = contextlib.nullcontext(InMemorySaver())

    async with checkpointer_ctx as checkpointer:
        wiki_backend = OpenWikiLocalShellBackend(
            docs_only=(command != "chat"),
            max_output_bytes=100_000,
            output_mode=output_mode,
            root_dir=str(cwd),
            timeout=120,
            virtual_mode=True,
        )

        backend = CompositeBackend(
            wiki_backend,
            {
                "/skills/": FilesystemBackend(
                    root_dir=str(openwiki_skills_dir),
                    virtual_mode=True,
                )
            }
        )

        middleware = []
        if command != "chat":
            middleware.append(OpenWikiIndexMiddleware(wiki_backend, output_mode))

        agent = create_deep_agent(
            model=model,
            tools=create_openwiki_connector_tools(),
            checkpointer=checkpointer,
            backend=backend,
            middleware=middleware,
            skills=["/skills/"],
            permissions=[
                FilesystemPermission(operations=["write"], paths=["/skills/**"], mode="deny")
            ],
            system_prompt=create_system_prompt(command, output_mode),
        )

        input_data = {
            "messages": [
                {
                    "role": "user",
                    "content": create_run_user_message(command, str(cwd), context, options),
                }
            ]
        }

        try:
            async for event in iter_openwiki_events(
                agent,
                input_data,
                thread_id=thread_id,
                debug=bool(options.debug),
            ):
                if options.onEvent:
                    options.onEvent(event)
        except Exception as error:
            try:
                await persist_run_metadata_if_changed(
                    command,
                    str(cwd),
                    model_id,
                    output_mode,
                    snapshot_before,
                )
            except Exception:
                pass
            raise error

    if command == "chat":
        checkpointer_path = os.path.expanduser("~/.openwiki/openwiki-py.sqlite")
        if os.path.exists(checkpointer_path):
            os.chmod(checkpointer_path, 0o600)

    await persist_run_metadata_if_changed(
        command,
        str(cwd),
        model_id,
        output_mode,
        snapshot_before,
    )

    return OpenWikiRunResult(
        command=command,
        model=model_id,
    )
