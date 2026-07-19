import os
import tempfile
import shutil
from openwiki_py.agent.skills import replace_skill_directories

def test_overwrites_bundled_skills_and_preserves_unrelated_skills():
    root = tempfile.mkdtemp(prefix="openwiki-skills-test-")
    source = os.path.join(root, "source")
    target = os.path.join(root, "target")

    try:
        os.makedirs(os.path.join(source, "existing"), exist_ok=True)
        os.makedirs(os.path.join(source, "blocked"), exist_ok=True)
        os.makedirs(os.path.join(target, "existing"), exist_ok=True)
        os.makedirs(os.path.join(target, "custom"), exist_ok=True)

        with open(os.path.join(source, "existing", "SKILL.md"), "w", encoding="utf-8") as f:
            f.write("latest")
        with open(os.path.join(source, "blocked", "SKILL.md"), "w", encoding="utf-8") as f:
            f.write("replaced")
        with open(os.path.join(target, "existing", "SKILL.md"), "w", encoding="utf-8") as f:
            f.write("stale")
        with open(os.path.join(target, "blocked"), "w", encoding="utf-8") as f:
            f.write("blocking file")
        with open(os.path.join(target, "custom", "SKILL.md"), "w", encoding="utf-8") as f:
            f.write("custom")

        replace_skill_directories(source, target)

        with open(os.path.join(target, "existing", "SKILL.md"), "r", encoding="utf-8") as f:
            assert f.read() == "latest"
        with open(os.path.join(target, "blocked", "SKILL.md"), "r", encoding="utf-8") as f:
            assert f.read() == "replaced"
        assert os.path.isdir(os.path.join(target, "blocked")) is True
        with open(os.path.join(target, "custom", "SKILL.md"), "r", encoding="utf-8") as f:
            assert f.read() == "custom"
    finally:
        shutil.rmtree(root, ignore_errors=True)

def test_ships_okf_migration_guidance_that_preserves_valid_extensions():
    # process.cwd() or equivalent in python is the repository root when running tests
    curr_dir = os.path.dirname(os.path.abspath(__file__))
    skill_path = os.path.abspath(os.path.join(curr_dir, "../skills/migrate-wiki-to-okf/SKILL.md"))
    
    with open(skill_path, "r", encoding="utf-8") as f:
        skill = f.read()

    assert "Preserve all valid existing front matter fields" in skill
    assert "`index.md` and `log.md` are reserved" in skill
    assert "timestamp: <Optional ISO 8601 datetime>" in skill
    assert "Never add `timestamp`" not in skill
    assert "fields outside this formatter" not in skill
