import json
import os
import re
import tempfile
from pathlib import Path
from typing import Dict, List, Optional
from openwiki_py.constants import (
    BASETEN_API_KEY_ENV_KEY,
    FIREWORKS_API_KEY_ENV_KEY,
    NEBIUS_API_KEY_ENV_KEY,
    NVIDIA_API_KEY_ENV_KEY,
    OPENAI_API_KEY_ENV_KEY,
    OPENAI_CHATGPT_ACCESS_TOKEN_ENV_KEY,
    OPENAI_CHATGPT_REFRESH_TOKEN_ENV_KEY,
    OPENAI_CHATGPT_EXPIRES_AT_ENV_KEY,
    OPENAI_CHATGPT_ACCOUNT_ID_ENV_KEY,
    OPENAI_CHATGPT_EMAIL_ENV_KEY,
    OPENAI_CHATGPT_PLAN_ENV_KEY,
    OPENAI_COMPATIBLE_API_KEY_ENV_KEY,
    OPENAI_COMPATIBLE_BASE_URL_ENV_KEY,
    ANTHROPIC_API_KEY_ENV_KEY,
    ANTHROPIC_BASE_URL_ENV_KEY,
    GEMINI_API_KEY_ENV_KEY,
    GOOGLE_CLOUD_PROJECT_ENV_KEY,
    GOOGLE_CLOUD_LOCATION_ENV_KEY,
    GOOGLE_APPLICATION_CREDENTIALS_ENV_KEY,
    OPENROUTER_API_KEY_ENV_KEY,
    BEDROCK_AWS_ACCESS_KEY_ID_ENV_KEY,
    BEDROCK_AWS_SECRET_ACCESS_KEY_ENV_KEY,
    BEDROCK_AWS_REGION_ENV_KEY,
    OPENWIKI_PROVIDER_ENV_KEY,
    OPENWIKI_MODEL_ID_ENV_KEY,
    OPENWIKI_PROVIDER_RETRY_ATTEMPTS_ENV_KEY,
    OPENWIKI_NOTION_TOKEN_ENV_KEY,
    OPENWIKI_NOTION_MCP_CLIENT_ID_ENV_KEY,
    OPENWIKI_NOTION_MCP_ACCESS_TOKEN_ENV_KEY,
    OPENWIKI_NOTION_MCP_REFRESH_TOKEN_ENV_KEY,
    OPENWIKI_SLACK_BOT_TOKEN_ENV_KEY,
    OPENWIKI_SLACK_CLIENT_ID_ENV_KEY,
    OPENWIKI_SLACK_CLIENT_SECRET_ENV_KEY,
    OPENWIKI_SLACK_USER_TOKEN_ENV_KEY,
    OPENWIKI_GMAIL_ACCESS_TOKEN_ENV_KEY,
    OPENWIKI_GMAIL_REFRESH_TOKEN_ENV_KEY,
    OPENWIKI_GOOGLE_CLIENT_ID_ENV_KEY,
    OPENWIKI_GOOGLE_CLIENT_SECRET_ENV_KEY,
    OPENWIKI_GOOGLE_ACCESS_TOKEN_ENV_KEY,
    OPENWIKI_GOOGLE_REFRESH_TOKEN_ENV_KEY,
    OPENWIKI_X_CLIENT_ID_ENV_KEY,
    OPENWIKI_X_CLIENT_SECRET_ENV_KEY,
    OPENWIKI_X_ACCESS_TOKEN_ENV_KEY,
    OPENWIKI_X_REFRESH_TOKEN_ENV_KEY,
    OPENWIKI_TAVILY_API_KEY_ENV_KEY,
    isValidModelId,
    normalizeProvider,
    resolveProviderRetryAttempts,
)
from openwiki_py.fs_errors import is_file_not_found_error

openwiki_env_dir = Path.home() / ".openwiki"
openwiki_env_path = openwiki_env_dir / ".env"

EnvMap = Dict[str, str]

class CredentialDiagnostic:
    def __init__(
        self,
        key: str,
        source: str,
        length: Optional[int],
        preview: str,
        warnings: List[str],
    ):
        self.key = key
        self.source = source
        self.length = length
        self.preview = preview
        self.warnings = warnings

    def to_dict(self):
        return {
            "key": self.key,
            "source": self.source,
            "length": self.length,
            "preview": self.preview,
            "warnings": self.warnings,
        }

MANAGED_ENV_KEYS = [
    BASETEN_API_KEY_ENV_KEY,
    FIREWORKS_API_KEY_ENV_KEY,
    NEBIUS_API_KEY_ENV_KEY,
    NVIDIA_API_KEY_ENV_KEY,
    OPENAI_API_KEY_ENV_KEY,
    OPENAI_CHATGPT_ACCESS_TOKEN_ENV_KEY,
    OPENAI_CHATGPT_REFRESH_TOKEN_ENV_KEY,
    OPENAI_CHATGPT_EXPIRES_AT_ENV_KEY,
    OPENAI_CHATGPT_ACCOUNT_ID_ENV_KEY,
    OPENAI_CHATGPT_EMAIL_ENV_KEY,
    OPENAI_CHATGPT_PLAN_ENV_KEY,
    OPENAI_COMPATIBLE_API_KEY_ENV_KEY,
    OPENAI_COMPATIBLE_BASE_URL_ENV_KEY,
    ANTHROPIC_API_KEY_ENV_KEY,
    ANTHROPIC_BASE_URL_ENV_KEY,
    GEMINI_API_KEY_ENV_KEY,
    GOOGLE_CLOUD_PROJECT_ENV_KEY,
    GOOGLE_CLOUD_LOCATION_ENV_KEY,
    GOOGLE_APPLICATION_CREDENTIALS_ENV_KEY,
    OPENROUTER_API_KEY_ENV_KEY,
    BEDROCK_AWS_ACCESS_KEY_ID_ENV_KEY,
    BEDROCK_AWS_SECRET_ACCESS_KEY_ENV_KEY,
    BEDROCK_AWS_REGION_ENV_KEY,
    OPENWIKI_PROVIDER_ENV_KEY,
    OPENWIKI_MODEL_ID_ENV_KEY,
    OPENWIKI_PROVIDER_RETRY_ATTEMPTS_ENV_KEY,
    OPENWIKI_NOTION_TOKEN_ENV_KEY,
    OPENWIKI_NOTION_MCP_CLIENT_ID_ENV_KEY,
    OPENWIKI_NOTION_MCP_ACCESS_TOKEN_ENV_KEY,
    OPENWIKI_NOTION_MCP_REFRESH_TOKEN_ENV_KEY,
    OPENWIKI_SLACK_BOT_TOKEN_ENV_KEY,
    OPENWIKI_SLACK_CLIENT_ID_ENV_KEY,
    OPENWIKI_SLACK_CLIENT_SECRET_ENV_KEY,
    OPENWIKI_SLACK_USER_TOKEN_ENV_KEY,
    OPENWIKI_GMAIL_ACCESS_TOKEN_ENV_KEY,
    OPENWIKI_GMAIL_REFRESH_TOKEN_ENV_KEY,
    OPENWIKI_GOOGLE_CLIENT_ID_ENV_KEY,
    OPENWIKI_GOOGLE_CLIENT_SECRET_ENV_KEY,
    OPENWIKI_GOOGLE_ACCESS_TOKEN_ENV_KEY,
    OPENWIKI_GOOGLE_REFRESH_TOKEN_ENV_KEY,
    OPENWIKI_X_CLIENT_ID_ENV_KEY,
    OPENWIKI_X_CLIENT_SECRET_ENV_KEY,
    OPENWIKI_X_ACCESS_TOKEN_ENV_KEY,
    OPENWIKI_X_REFRESH_TOKEN_ENV_KEY,
    OPENWIKI_TAVILY_API_KEY_ENV_KEY,
    "OPENWIKI_HTTPS_OAUTH_REDIRECT_URI",
    "OPENWIKI_OAUTH_CALLBACK_PORT",
    "LANGSMITH_API_KEY",
    "LANGCHAIN_PROJECT",
    "LANGCHAIN_TRACING_V2",
]

NON_CREDENTIAL_ENV_KEYS = {
    "LANGCHAIN_PROJECT",
    "LANGCHAIN_TRACING_V2",
}

CREDENTIAL_DIAGNOSTIC_ENV_KEYS = [OPENWIKI_PROVIDER_ENV_KEY] + [
    key for key in MANAGED_ENV_KEYS if key != OPENWIKI_PROVIDER_ENV_KEY and key not in NON_CREDENTIAL_ENV_KEYS
]

DEBUG_ENV_KEYS = MANAGED_ENV_KEYS + ["LANGCHAIN_ENDPOINT"]

managed_env_keys_list = MANAGED_ENV_KEYS
deprecated_env_keys = ["OPENAI_ORG_ID", "OPENAI_PROJECT"]

shell_env_at_startup: Optional[EnvMap] = None
saved_env_at_startup: Optional[EnvMap] = None

def capture_shell_env() -> None:
    global shell_env_at_startup
    if shell_env_at_startup is not None:
        return
    snapshot: EnvMap = {}
    for key in CREDENTIAL_DIAGNOSTIC_ENV_KEYS:
        val = os.environ.get(key)
        if val is not None:
            snapshot[key] = val
    shell_env_at_startup = snapshot

def get_shell_env_value(key: str) -> Optional[str]:
    return shell_env_at_startup.get(key) if shell_env_at_startup else None

def get_saved_env_value(key: str) -> Optional[str]:
    return saved_env_at_startup.get(key) if saved_env_at_startup else None

async def load_openwiki_env() -> EnvMap:
    global saved_env_at_startup
    capture_shell_env()
    env = await read_openwiki_env()
    if saved_env_at_startup is None:
        saved_env_at_startup = env.copy()
    for key, value in env.items():
        if key in deprecated_env_keys:
            continue
        if key not in os.environ:
            os.environ[key] = value
    return env

async def get_credential_diagnostics() -> List[CredentialDiagnostic]:
    file_env = await read_openwiki_env()
    return [create_credential_diagnostic(key, file_env) for key in CREDENTIAL_DIAGNOSTIC_ENV_KEYS]

async def save_openwiki_env(updates: EnvMap) -> None:
    capture_shell_env()
    current_env = await read_openwiki_env()
    next_env = {**current_env, **updates}
    
    for key in deprecated_env_keys:
        next_env.pop(key, None)
        
    for key in list(next_env.keys()):
        if next_env[key] == "":
            next_env.pop(key)
            
    openwiki_env_dir.mkdir(parents=True, exist_ok=True)
    os.chmod(openwiki_env_dir, 0o700)
    
    # Atomic replace
    formatted = format_env(next_env)
    with tempfile.NamedTemporaryFile("w", dir=openwiki_env_dir, delete=False, encoding="utf-8") as temp_file:
        temp_file.write(formatted)
        temp_path = Path(temp_file.name)
        
    temp_path.chmod(0o600)
    temp_path.replace(openwiki_env_path)
    
    for key, value in updates.items():
        if shell_env_at_startup and key in shell_env_at_startup:
            continue
        if value == "":
            os.environ.pop(key, None)
        else:
            os.environ[key] = value

def create_credential_diagnostic(key: str, file_env: EnvMap) -> CredentialDiagnostic:
    process_value = os.environ.get(key)
    file_value = file_env.get(key)
    value = process_value if process_value is not None else file_value
    source = get_credential_source(process_value, file_value)
    
    if value is None:
        return CredentialDiagnostic(
            key=key,
            source=source,
            length=None,
            preview="<unset>",
            warnings=[],
        )
        
    return CredentialDiagnostic(
        key=key,
        source=source,
        length=len(value),
        preview=repr(value) if is_non_secret_diagnostic_key(key) else create_credential_preview(value),
        warnings=get_model_warnings(value) if key == OPENWIKI_MODEL_ID_ENV_KEY else (
            get_provider_warnings(value) if key == OPENWIKI_PROVIDER_ENV_KEY else (
                get_retry_attempts_warnings(value) if key == OPENWIKI_PROVIDER_RETRY_ATTEMPTS_ENV_KEY else (
                    get_credential_warnings(value)
                )
            )
        ),
    )

def get_credential_source(process_value: Optional[str], file_value: Optional[str]) -> str:
    if process_value is not None and file_value is not None:
        return "process.env over ~/.openwiki/.env"
    if process_value is not None:
        return "process.env"
    if file_value is not None:
        return "~/.openwiki/.env"
    return "unset"

def is_non_secret_diagnostic_key(key: str) -> bool:
    return key in (
        OPENWIKI_MODEL_ID_ENV_KEY,
        OPENWIKI_PROVIDER_ENV_KEY,
        OPENWIKI_PROVIDER_RETRY_ATTEMPTS_ENV_KEY,
        ANTHROPIC_BASE_URL_ENV_KEY,
        OPENAI_COMPATIBLE_BASE_URL_ENV_KEY,
        BEDROCK_AWS_REGION_ENV_KEY,
        GOOGLE_CLOUD_PROJECT_ENV_KEY,
        GOOGLE_CLOUD_LOCATION_ENV_KEY,
        GOOGLE_APPLICATION_CREDENTIALS_ENV_KEY,
    )

def create_credential_preview(value: str) -> str:
    if len(value) <= 10:
        return json.dumps("*" * len(value))
    return json.dumps(f"{value[:6]}...{value[-4:]}")

def get_credential_warnings(value: str) -> List[str]:
    warnings: List[str] = []
    if value != value.strip():
        warnings.append("leading/trailing whitespace")
    if "\n" in value or "\r" in value:
        warnings.append("contains newline")
    if '"' in value or "'" in value:
        warnings.append("contains quote character")
    if re.search(r"\[[^\]]+\]", value):
        warnings.append("contains bracketed suffix/text")
    return warnings

def get_model_warnings(value: str) -> List[str]:
    return [] if isValidModelId(value) else ["invalid model ID"]

def get_provider_warnings(value: str) -> List[str]:
    return [] if normalizeProvider(value) is not None else ["invalid provider"]

def get_retry_attempts_warnings(value: str) -> List[str]:
    try:
        resolveProviderRetryAttempts({OPENWIKI_PROVIDER_RETRY_ATTEMPTS_ENV_KEY: value})
        return []
    except Exception:
        return ["invalid retry attempts"]

async def read_openwiki_env() -> EnvMap:
    try:
        content = openwiki_env_path.read_text(encoding="utf-8")
        return parse_env(content)
    except Exception as error:
        if is_file_not_found_error(error):
            return {}
        raise error

def read_openwiki_env_sync() -> EnvMap:
    try:
        content = openwiki_env_path.read_text(encoding="utf-8")
        return parse_env(content)
    except Exception as error:
        if is_file_not_found_error(error):
            return {}
        raise error

def load_openwiki_env_sync() -> EnvMap:
    global saved_env_at_startup
    capture_shell_env()
    env = read_openwiki_env_sync()
    if saved_env_at_startup is None:
        saved_env_at_startup = env.copy()
    for key, value in env.items():
        if key in deprecated_env_keys:
            continue
        if key not in os.environ:
            os.environ[key] = value
    return env

def save_openwiki_env_sync(updates: EnvMap) -> None:
    capture_shell_env()
    current_env = read_openwiki_env_sync()
    next_env = {**current_env, **updates}
    
    for key in deprecated_env_keys:
        next_env.pop(key, None)
        
    for key in list(next_env.keys()):
        if next_env[key] == "":
            next_env.pop(key)
            
    openwiki_env_dir.mkdir(parents=True, exist_ok=True)
    os.chmod(openwiki_env_dir, 0o700)
    
    formatted = format_env(next_env)
    with tempfile.NamedTemporaryFile("w", dir=openwiki_env_dir, delete=False, encoding="utf-8") as temp_file:
        temp_file.write(formatted)
        temp_path = Path(temp_file.name)
        
    temp_path.chmod(0o600)
    temp_path.replace(openwiki_env_path)
    
    for key, value in updates.items():
        if shell_env_at_startup and key in shell_env_at_startup:
            continue
        if value == "":
            os.environ.pop(key, None)
        else:
            os.environ[key] = value

def parse_env(content: str) -> EnvMap:
    env: EnvMap = {}
    for raw_line in content.splitlines():
        line = raw_line.strip()
        if len(line) == 0 or line.startswith("#"):
            continue
        equals_idx = line.find("=")
        if equals_idx <= 0:
            continue
        key = line[:equals_idx].strip()
        raw_val = line[equals_idx + 1:].strip()
        if not re.match(r"^[A-Z_][A-Z0-9_]*$", key):
            continue
        env[key] = parse_env_value(raw_val)
    return env

def parse_env_value(value: str) -> str:
    if value.startswith('"') and value.endswith('"'):
        return (
            value[1:-1]
            .replace("\\n", "\n")
            .replace("\\r", "\r")
            .replace('\\"', '"')
            .replace("\\\\", "\\")
        )
    return value

def format_env(env: EnvMap) -> str:
    keys = [key for key in managed_env_keys_list if env.get(key) is not None] + sorted(
        [key for key in env.keys() if key not in managed_env_keys_list]
    )
    return "".join(f"{key}={format_env_value(env[key])}\n" for key in keys)

def format_env_value(value: str) -> str:
    escaped = (
        value.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", "\\n")
        .replace("\r", "\\r")
    )
    return f'"{escaped}"'

formatEnv = format_env

