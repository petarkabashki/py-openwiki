import pytest
import tempfile
import shutil
from pathlib import Path
import openwiki_py.openwiki_home
import openwiki_py.onboarding

@pytest.fixture(scope="session", autouse=True)
def mock_openwiki_home():
    temp_dir = tempfile.mkdtemp(prefix="openwiki-test-home-")
    temp_path = Path(temp_dir)
    
    # Backup original values
    orig_home = openwiki_py.openwiki_home.openwiki_home_dir
    orig_conn = openwiki_py.openwiki_home.openwiki_connectors_dir
    orig_local = openwiki_py.openwiki_home.openwiki_local_wiki_dir
    orig_skills = openwiki_py.openwiki_home.openwiki_skills_dir
    
    orig_onb = openwiki_py.onboarding.openwiki_onboarding_path
    orig_inst = openwiki_py.onboarding.openwiki_instructions_path
    
    # Override paths
    openwiki_py.openwiki_home.openwiki_home_dir = temp_path / ".openwiki"
    openwiki_py.openwiki_home.openwiki_connectors_dir = temp_path / ".openwiki" / "connectors"
    openwiki_py.openwiki_home.openwiki_local_wiki_dir = temp_path / ".openwiki" / "wiki"
    openwiki_py.openwiki_home.openwiki_skills_dir = temp_path / ".openwiki" / "skills"
    
    openwiki_py.onboarding.openwiki_onboarding_path = temp_path / ".openwiki" / "onboarding.json"
    openwiki_py.onboarding.openwiki_instructions_path = temp_path / ".openwiki" / "INSTRUCTIONS.md"
    
    yield
    
    # Restore original values
    openwiki_py.openwiki_home.openwiki_home_dir = orig_home
    openwiki_py.openwiki_home.openwiki_connectors_dir = orig_conn
    openwiki_py.openwiki_home.openwiki_local_wiki_dir = orig_local
    openwiki_py.openwiki_home.openwiki_skills_dir = orig_skills
    
    openwiki_py.onboarding.openwiki_onboarding_path = orig_onb
    openwiki_py.onboarding.openwiki_instructions_path = orig_inst
    
    shutil.rmtree(temp_dir, ignore_errors=True)
