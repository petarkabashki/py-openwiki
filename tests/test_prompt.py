import re
from openwiki_py.agent.prompt import create_system_prompt

def test_repository_mode_filesystem_path_guidance():
    commands = ["init", "update", "chat"]
    for command in commands:
        prompt = create_system_prompt(command, "repository")
        # The canonical location must be the repo-local /openwiki, never the
        # personal-brain home dir.
        assert not re.search(r"lives in ~/\.openwiki/wiki", prompt)
        assert not re.search(r"inspect ~/\.openwiki/wiki first", prompt)
        assert "/openwiki" in prompt

def test_local_wiki_mode_filesystem_path_guidance():
    commands = ["init", "update", "chat"]
    for command in commands:
        prompt = create_system_prompt(command, "local-wiki")
        assert "~/.openwiki/wiki" in prompt
        assert "/quickstart.md" in prompt

def test_both_modes_forbid_typing_host_paths():
    for output_mode in ["repository", "local-wiki"]:
        prompt = create_system_prompt("update", output_mode)
        assert re.search(r"Never type ~, ~/\.openwiki/wiki, or host paths", prompt)
