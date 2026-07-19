import pytest
from unittest.mock import MagicMock
from langchain_core.messages import ToolMessage
from openwiki_py.agent.docs_only_backend import MUTATION_PATH_METADATA_KEY
from openwiki_py.agent.frontmatter import (
    validate_okf_frontmatter,
    add_frontmatter_warning,
)

def markdown(frontmatter: str) -> str:
    return f"---\n{frontmatter}\n---\n\n# Page\n"

class MockBackend:
    def __init__(self, content: str):
        self.content = content

    async def read_raw(self, file_path: str):
        return MagicMock(
            data={
                "content": self.content,
                "created_at": "2026-07-13T00:00:00.000Z",
                "mimeType": "text/markdown",
                "modified_at": "2026-07-13T00:00:00.000Z",
            },
            error=None,
        )

def mutation_message(path="/openwiki/page.md") -> ToolMessage:
    return ToolMessage(
        content="Successfully wrote file.",
        metadata={MUTATION_PATH_METADATA_KEY: path},
        tool_call_id="write-1",
    )

def test_accepts_required_type_and_supported_optional_fields():
    assert validate_okf_frontmatter(markdown("type: Reference")) == {"valid": True}
    
    fm = "\n".join([
        "type: API Endpoint",
        'title: "Create order"',
        "description: >-",
        "  Creates a completed",
        "  order.",
        "resource: https://example.com/orders",
        "tags:",
        "  - api",
        "  - orders",
    ])
    assert validate_okf_frontmatter(markdown(fm)) == {"valid": True}

def test_accepts_okf_timestamp_and_producer_extensions():
    fm = "\n".join([
        "type: Reference",
        'timestamp: "2026-07-16T20:00:00Z"',
        "author: steve",
        "confidence: 0.95",
        "status: verified",
    ])
    assert validate_okf_frontmatter(markdown(fm)) == {"valid": True}

def test_reports_deterministic_delimiter_and_required_field_issues():
    assert validate_okf_frontmatter("# Page") == {
        "issues": [
            {
                "code": "missing_opening_delimiter",
                "line": 1,
                "message": "File must begin with `---`.",
            }
        ],
        "valid": False,
    }
    
    assert validate_okf_frontmatter("---\ntype: Reference") == {
        "issues": [
            {
                "code": "missing_closing_delimiter",
                "message": "Opening front matter has no closing `---` delimiter.",
            }
        ],
        "valid": False,
    }
    
    assert validate_okf_frontmatter(markdown("title: Page")) == {
        "issues": [
            {
                "code": "missing_type",
                "message": "Required field `type` is missing.",
            }
        ],
        "valid": False,
    }

def test_reports_malformed_and_duplicate_yaml():
    for fm in ["type: [unterminated", "type: Reference\ntype: Playbook"]:
        result = validate_okf_frontmatter(markdown(fm))
        assert result["valid"] is False
        assert result["issues"][0]["code"] == "invalid_yaml"
        
    malformed = validate_okf_frontmatter(markdown("type: Reference\ndescription: [unterminated"))
    assert malformed["valid"] is False
    assert "line 3" in malformed["issues"][0]["message"]

def test_reports_mistyped_standard_fields():
    fm = "\n".join([
        "type: Reference",
        "timestamp: [Not a string]",
        "title: [Not a string]",
        "description: 123",
        "tags: docs, api",
        "producer_extension: preserved",
    ])
    result = validate_okf_frontmatter(markdown(fm))
    assert result["valid"] is False
    codes = [issue["code"] for issue in result["issues"]]
    assert "invalid_title" in codes
    assert "invalid_description" in codes
    assert "invalid_timestamp" in codes
    assert "invalid_tags" in codes

@pytest.mark.asyncio
async def test_appends_actionable_warning_after_invalid_write():
    message = mutation_message()
    backend = MockBackend("# Missing front matter")
    
    await add_frontmatter_warning(
        message,
        backend,
        "repository",
        "write_file",
    )
    
    assert "YAML front matter was NOT formatted properly" in message.content
