from openwiki_py.agent.prompt import create_system_prompt

def test_describes_google_okf_v01_frontmatter_and_preservation_rules():
    prompt = create_system_prompt("init", "repository")

    assert "Only `type` is required" in prompt
    assert "`timestamp` is an optional ISO 8601 datetime" in prompt
    assert "Preserve all existing producer-defined front matter fields" in prompt
    assert "`index.md` and `log.md` are reserved OKF documents" in prompt
    assert "Required fields are: `title`" not in prompt
    assert "do not add front matter fields outside the formatter above" not in prompt
