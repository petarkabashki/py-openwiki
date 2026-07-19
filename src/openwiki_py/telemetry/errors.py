from typing import Any, Optional

TelemetryErrorClass = str

def classify_error(error: Any) -> TelemetryErrorClass:
    if isinstance(error, Exception) and error.__class__.__name__ == "AbortError":
        return "aborted"

    status = extract_status(error)
    if status in (401, 403):
        return "provider_auth"
    if status == 429:
        return "provider_rate_limit"

    message = str(error).lower() if error else ""
    if "is required to run openwiki" in message:
        return "missing_config" if "base url" in message else "missing_credentials"

    if "invalid model id" in message:
        return "invalid_model"
    if any(x in message for x in ("timeout", "timed out", "etimedout")):
        return "provider_timeout"
    if any(x in message for x in ("econnrefused", "enotfound", "network", "fetch failed")):
        return "network"

    # Errno check for file errors in python
    code = getattr(error, "errno", None)
    # Common filesystem errnos: ENOENT = 2, EACCES = 13, EPERM = 1
    if code in (2, 13, 1):
        return "filesystem"

    return "agent_error"

def extract_status(error: Any) -> Optional[int]:
    if not error or not hasattr(error, "__dict__") and not isinstance(error, dict):
        return None

    # Best effort extraction
    raw = None
    if isinstance(error, dict):
        raw = error.get("status") or error.get("statusCode")
    else:
        raw = getattr(error, "status", None) or getattr(error, "statusCode", None)

    if isinstance(raw, int):
        return raw
    return None
