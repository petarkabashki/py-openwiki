from openwiki_py.telemetry.senders import build_run_event, record_run
from openwiki_py.telemetry.record_run_safe import record_run_safe
from openwiki_py.telemetry.install_id import first_run_notice_pending
from openwiki_py.telemetry.config import (
    FIRST_RUN_NOTICE_BODY,
    FIRST_RUN_NOTICE_OPT_OUT,
    FIRST_RUN_NOTICE_VERIFY,
)
from openwiki_py.telemetry.errors import classify_error
from openwiki_py.telemetry.gates import is_ci_environment, is_telemetry_disabled

__all__ = [
    "build_run_event",
    "record_run",
    "record_run_safe",
    "first_run_notice_pending",
    "FIRST_RUN_NOTICE_BODY",
    "FIRST_RUN_NOTICE_OPT_OUT",
    "FIRST_RUN_NOTICE_VERIFY",
    "classify_error",
    "is_ci_environment",
    "is_telemetry_disabled",
]
