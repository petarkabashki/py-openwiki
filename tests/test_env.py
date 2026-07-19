from openwiki_py.env import formatEnv, MANAGED_ENV_KEYS, parse_env

def test_parse_env_simple():
    assert parse_env("OPENWIKI_PROVIDER=anthropic\n") == {"OPENWIKI_PROVIDER": "anthropic"}

def test_parse_env_comments_and_blank():
    content = "\n".join(["# a comment", "", "OPENAI_API_KEY=abc", "   "])
    assert parse_env(content) == {"OPENAI_API_KEY": "abc"}

def test_parse_env_ignores_invalid_lines():
    assert parse_env("noequalshere\n=value\n") == {}

def test_parse_env_rejects_non_upper_snake():
    assert parse_env("lowercase=x\nMixed_Case=y\nOK_KEY=z\n") == {"OK_KEY": "z"}

def test_parse_env_unquotes_double_quoted():
    assert parse_env('ANTHROPIC_BASE_URL="https://a.example/v1"\n') == {"ANTHROPIC_BASE_URL": "https://a.example/v1"}
    assert parse_env('OPENAI_API_KEY="line1\\nline2"\n') == {"OPENAI_API_KEY": "line1\nline2"}
    assert parse_env('OPENAI_API_KEY="a\\"b\\\\c"\n') == {"OPENAI_API_KEY": 'a"b\\c'}

def test_parse_env_unquoted():
    assert parse_env("OPENWIKI_MODEL_ID=gpt-5.5\n") == {"OPENWIKI_MODEL_ID": "gpt-5.5"}

def test_parse_env_carriage_returns():
    assert parse_env('OPENAI_API_KEY="line1\\rline2"\n') == {"OPENAI_API_KEY": "line1\rline2"}
    assert parse_env('OPENAI_API_KEY="line1\\r\\nline2"\n') == {"OPENAI_API_KEY": "line1\r\nline2"}


def test_format_env_basic():
    assert formatEnv({"OPENAI_API_KEY": "abc"}) == 'OPENAI_API_KEY="abc"\n'
    assert formatEnv({"OPENAI_API_KEY": 'a"b\\c\nd'}) == 'OPENAI_API_KEY="a\\"b\\\\c\\nd"\n'

def test_format_env_carriage_returns():
    assert formatEnv({"OPENAI_API_KEY": "line1\rline2"}) == 'OPENAI_API_KEY="line1\\rline2"\n'
    assert formatEnv({"OPENAI_API_KEY": "line1\r\nline2"}) == 'OPENAI_API_KEY="line1\\r\\nline2"\n'

def test_format_env_ordering():
    formatted = formatEnv({
        "ZZZ_CUSTOM": "z",
        "AAA_CUSTOM": "a",
        "NEBIUS_API_KEY": "n",
        "OPENWIKI_PROVIDER_RETRY_ATTEMPTS": "3",
        "OPENWIKI_PROVIDER": "anthropic",
        "GOOGLE_CLOUD_PROJECT": "proj",
        "ANTHROPIC_API_KEY": "k",
    })
    keys = [line.split("=")[0] for line in formatted.strip().split("\n")]
    assert keys == [
        "NEBIUS_API_KEY",
        "ANTHROPIC_API_KEY",
        "GOOGLE_CLOUD_PROJECT",
        "OPENWIKI_PROVIDER",
        "OPENWIKI_PROVIDER_RETRY_ATTEMPTS",
        "AAA_CUSTOM",
        "ZZZ_CUSTOM",
    ]


def test_managed_env_keys():
    assert "GOOGLE_CLOUD_PROJECT" in MANAGED_ENV_KEYS
    assert "GOOGLE_CLOUD_LOCATION" in MANAGED_ENV_KEYS
    assert "GOOGLE_APPLICATION_CREDENTIALS" in MANAGED_ENV_KEYS
    assert "GEMINI_API_KEY" in MANAGED_ENV_KEYS


def test_round_trip():
    original = {
        "OPENAI_API_KEY": 'weird "value" with\nnewline and \\ backslash',
        "ANTHROPIC_BASE_URL": "https://gateway.example/anthropic",
        "OPENWIKI_MODEL_ID": "claude-opus-4-8",
    }
    assert parse_env(formatEnv(original)) == original

def test_round_trip_carriage_returns():
    original = {
        "OPENAI_API_KEY": "value with\r carriage return",
        "ANTHROPIC_BASE_URL": "value with\r\n crlf pair",
    }
    assert parse_env(formatEnv(original)) == original
