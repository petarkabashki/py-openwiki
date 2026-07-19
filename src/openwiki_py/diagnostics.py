import os
import re
from typing import Any
from openwiki_py.constants import (
    BASETEN_API_KEY_ENV_KEY,
    BEDROCK_AWS_ACCESS_KEY_ID_ENV_KEY,
    BEDROCK_AWS_SECRET_ACCESS_KEY_ENV_KEY,
    FIREWORKS_API_KEY_ENV_KEY,
    GEMINI_API_KEY_ENV_KEY,
    NEBIUS_API_KEY_ENV_KEY,
    NVIDIA_API_KEY_ENV_KEY,
    OPENAI_API_KEY_ENV_KEY,
    OPENAI_COMPATIBLE_API_KEY_ENV_KEY,
    ANTHROPIC_API_KEY_ENV_KEY,
    OPENROUTER_API_KEY_ENV_KEY,
)

def sanitize_diagnostic_text(value: str) -> str:
    sanitized = value
    keys_to_redact = [
        BASETEN_API_KEY_ENV_KEY,
        BEDROCK_AWS_ACCESS_KEY_ID_ENV_KEY,
        BEDROCK_AWS_SECRET_ACCESS_KEY_ENV_KEY,
        FIREWORKS_API_KEY_ENV_KEY,
        GEMINI_API_KEY_ENV_KEY,
        NEBIUS_API_KEY_ENV_KEY,
        NVIDIA_API_KEY_ENV_KEY,
        OPENAI_API_KEY_ENV_KEY,
        OPENAI_COMPATIBLE_API_KEY_ENV_KEY,
        ANTHROPIC_API_KEY_ENV_KEY,
        OPENROUTER_API_KEY_ENV_KEY,
        "LANGSMITH_API_KEY",
    ]
    
    for key in keys_to_redact:
        secret = os.environ.get(key)
        if secret and len(secret) > 0:
            sanitized = sanitized.replace(secret, f"[REDACTED:{key}]")
            
    # Redact common pattern shapes
    sanitized = re.sub(
        r"(Incorrect API key provided:\s*)([^\s.]+)",
        r"\1[REDACTED:API_KEY]",
        sanitized,
        flags=re.IGNORECASE,
    )
    sanitized = re.sub(r"\bBearer\s+[A-Za-z0-9._~+/=-]+", "Bearer [REDACTED]", sanitized)
    sanitized = re.sub(r"\bsk-or-v1-[A-Za-z0-9_-]+", "[REDACTED:OPENROUTER_API_KEY]", sanitized)
    sanitized = re.sub(r"\bsk-[A-Za-z0-9_-]+", "[REDACTED:API_KEY]", sanitized)
    sanitized = re.sub(r"\bls[v_][A-Za-z0-9_-]+", "[REDACTED:LANGSMITH_API_KEY]", sanitized)
    
    return sanitized

SECRET_KEY_PATTERN_SOURCE = "api[-_]?key|authorization|bearer|token|secret|password|user_id|cookie"

def is_secret_like_key(key: str) -> bool:
    return bool(re.search(SECRET_KEY_PATTERN_SOURCE, key, re.IGNORECASE))

def is_openrouter_server_error(error: Any, message: str) -> bool:
    if isinstance(error, dict):
        status = error.get("statusCode") or error.get("status")
        # Check if error name or metadata is OpenRouterError
        name = error.get("name") if isinstance(error, dict) else (getattr(error, "name", None) if hasattr(error, "name") else None)
        if (status == 500 or status == "500") and (name == "OpenRouterError" or "metadata" in error):
            return True
            
    # Exception objects
    if hasattr(error, "status_code"):
        status = getattr(error, "status_code")
        if status == 500 or status == "500":
            return True
            
    err_str = str(error)
    if "OpenRouterError" in err_str or "Internal Server Error" in message:
        return bool(re.search(r"\b500\b|Internal Server Error", message, re.IGNORECASE))
        
    return False

def get_error_message(error: Any) -> str:
    message = str(error)
    if isinstance(error, Exception) and hasattr(error, "message"):
        message = getattr(error, "message")
    elif isinstance(error, Exception):
        message = str(error)
        
    if not message:
        message = "OpenWiki agent run failed."
        
    if is_openrouter_server_error(error, message):
        return (
            "OpenRouter/provider returned 500 Internal Server Error. "
            "Try retrying or switching models with /model. "
            "Run with OPENWIKI_DEBUG=1 to show provider metadata."
        )
        
    return sanitize_diagnostic_text(message)

def is_auth_error(error: Any, message: str) -> bool:
    status = None
    if isinstance(error, dict):
        status = error.get("statusCode") or error.get("status")
    elif hasattr(error, "status_code"):
        status = getattr(error, "status_code")
        
    if status in (401, 403, "401", "403"):
        return True
        
    auth_patterns = (
        r"\b40[13]\b|incorrect api key|invalid api key|unauthorized|forbidden|"
        r"authentication|permission denied|not authorized"
    )
    return bool(re.search(auth_patterns, message, re.IGNORECASE))
