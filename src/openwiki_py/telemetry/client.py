import posthog
from openwiki_py.telemetry.config import (
    DEFAULT_POSTHOG_HOST,
    DEFAULT_POSTHOG_KEY,
    FLUSH_TIMEOUT_MS,
)

def capture(distinct_id: str, event_name: str, properties: dict) -> bool:
    if not DEFAULT_POSTHOG_KEY:
        return False

    client = posthog.Posthog(
        DEFAULT_POSTHOG_KEY,
        host=DEFAULT_POSTHOG_HOST,
        sync_mode=True,
        disable_geoip=True,
        is_server=False,
        timeout=int(FLUSH_TIMEOUT_MS / 1000),
    )

    try:
        client.capture(
            distinct_id=distinct_id,
            event=event_name,
            properties=properties,
        )
    except Exception:
        return False
    finally:
        try:
            client.shutdown()
        except Exception:
            pass

    return True
