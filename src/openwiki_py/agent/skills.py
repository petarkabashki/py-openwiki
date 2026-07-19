import os
import shutil
import importlib.resources
from openwiki_py.openwiki_home import ensure_openwiki_home, openwiki_skills_dir

def resolve_bundled_skills_dir() -> str:
    # 1. Try to find the package data directory (openwiki_py/data/skills)
    try:
        pkg_path = importlib.resources.files("openwiki_py") / "data" / "skills"
        path_str = str(pkg_path)
        if os.path.exists(path_str) and os.path.isdir(path_str):
            return path_str
    except Exception:
        pass

    # 2. Try to fallback to the monorepo root skills directory
    curr_dir = os.path.dirname(os.path.abspath(__file__))
    monorepo_skills = os.path.abspath(os.path.join(curr_dir, "../../../../skills"))
    if os.path.exists(monorepo_skills) and os.path.isdir(monorepo_skills):
        return monorepo_skills

    # 3. Fallback path
    return "/openwiki/skills"

def replace_skill_directories(source_dir: str, target_dir: str) -> None:
    if not os.path.exists(source_dir):
        return
        
    os.makedirs(target_dir, exist_ok=True)
    for name in os.listdir(source_dir):
        source_path = os.path.join(source_dir, name)
        if os.path.isdir(source_path):
            target_path = os.path.join(target_dir, name)
            if os.path.exists(target_path):
                if os.path.isdir(target_path):
                    shutil.rmtree(target_path)
                else:
                    os.remove(target_path)
            shutil.copytree(source_path, target_path)

def sync_bundled_skills() -> None:
    ensure_openwiki_home()
    source_dir = resolve_bundled_skills_dir()
    replace_skill_directories(source_dir, str(openwiki_skills_dir))

async def async_sync_bundled_skills() -> None:
    # Runs the synchronous sync_bundled_skills in a thread pool to avoid blocking async event loop
    import asyncio
    loop = asyncio.get_running_loop()
    await loop.run_in_executor(None, sync_bundled_skills)
