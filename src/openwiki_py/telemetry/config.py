import os
from openwiki_py.openwiki_home import openwiki_home_dir

DEFAULT_POSTHOG_KEY = "phc_Cki9DqcLbYkGudQaiaTSAfQZxXvjL6EyoaQjEJGJrwPF"
DEFAULT_POSTHOG_HOST = "https://us.i.posthog.com"

INSTALL_ID_PATH = os.path.join(str(openwiki_home_dir), "install-id")
FLUSH_TIMEOUT_MS = 3000
TELEMETRY_RUN_EVENT = "openwiki_run"

FIRST_RUN_NOTICE_BODY = (
    "OpenWiki collects anonymous, aggregate usage data: which command you run (init or update), "
    "the brain mode and model provider you set up, whether runs succeed or fail (and a general error category), "
    "and which connectors you configured. No file contents, repository data, credentials, prompts, "
    "model output, IP address, or personal information are ever collected."
)
FIRST_RUN_NOTICE_OPT_OUT = (
    "Opt out anytime: set OPENWIKI_TELEMETRY_DISABLED=1 (or DO_NOT_TRACK=1). "
    "Add it to ~/.openwiki/.env to make it permanent."
)
FIRST_RUN_NOTICE_VERIFY = (
    "To see what data we capture, add the --telemetry-file=<path> to any run."
)
