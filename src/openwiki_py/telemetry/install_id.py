import os
import uuid
from typing import Tuple
from openwiki_py.telemetry.config import INSTALL_ID_PATH
from openwiki_py.telemetry.gates import notice_suppressed
from openwiki_py.openwiki_home import openwiki_home_dir

def get_or_create_install_id() -> Tuple[str, bool]:
    try:
        if os.path.exists(INSTALL_ID_PATH):
            with open(INSTALL_ID_PATH, "r", encoding="utf-8") as f:
                existing = f.read().strip()
            if existing:
                return existing, False
    except Exception:
        pass

    new_id = str(uuid.uuid4())
    try:
        os.makedirs(str(openwiki_home_dir), exist_ok=True)
        # Try to restrict folder permissions to 0o700 if on POSIX
        if os.name == "posix":
            os.chmod(str(openwiki_home_dir), 0o700)
            
        with open(INSTALL_ID_PATH, "w", encoding="utf-8") as f:
            f.write(f"{new_id}\n")
            
        if os.name == "posix":
            os.chmod(INSTALL_ID_PATH, 0o600)
    except Exception:
        pass

    return new_id, True

def first_run_notice_pending() -> bool:
    if notice_suppressed():
        return False

    try:
        return get_or_create_install_id()[1]
    except Exception:
        return False
