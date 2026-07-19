import os
import pytest
from openwiki_py.commands import (
    parse_command,
    should_run_non_interactively,
    HelpCommand,
    RunCommand,
    ErrorCommand,
    CronCommand,
)

@pytest.fixture(autouse=True)
def clean_env():
    original_node_env = os.environ.get("NODE_ENV")
    original_dev_flag = os.environ.get("OPENWIKI_DEV")
    original_debug = os.environ.get("OPENWIKI_DEBUG")
    
    os.environ.pop("NODE_ENV", None)
    os.environ.pop("OPENWIKI_DEV", None)
    os.environ.pop("OPENWIKI_DEBUG", None)
    
    yield
    
    if original_node_env is None:
        os.environ.pop("NODE_ENV", None)
    else:
        os.environ["NODE_ENV"] = original_node_env

    if original_dev_flag is None:
        os.environ.pop("OPENWIKI_DEV", None)
    else:
        os.environ["OPENWIKI_DEV"] = original_dev_flag

    if original_debug is None:
        os.environ.pop("OPENWIKI_DEBUG", None)
    else:
        os.environ["OPENWIKI_DEBUG"] = original_debug

def test_debug_sets_env_and_still_parses():
    assert "OPENWIKI_DEBUG" not in os.environ
    result = parse_command(["--debug", "--init"])
    assert os.environ.get("OPENWIKI_DEBUG") == "1"
    assert isinstance(result, RunCommand)
    assert result.command == "init"

def test_without_debug_env_stays_unset():
    parse_command(["--init"])
    assert "OPENWIKI_DEBUG" not in os.environ

def test_help_returns_help():
    assert isinstance(parse_command(["--help"]), HelpCommand)
    assert isinstance(parse_command(["-h"]), HelpCommand)

def test_help_anywhere_wins():
    assert isinstance(parse_command(["--init", "--help"]), HelpCommand)

def test_no_args_is_interactive_chat():
    result = parse_command([])
    assert isinstance(result, RunCommand)
    assert result.command == "chat"
    assert result.mode == "code"
    assert result.modeSource == "default"
    assert result.shouldStart is False
    assert result.userMessage is None
    assert result.print is False
    assert result.dryRun is False
    assert result.modelId is None

def test_explicit_mode_without_message():
    r1 = parse_command(["personal"])
    assert isinstance(r1, RunCommand)
    assert r1.command == "chat"
    assert r1.mode == "personal"
    assert r1.modeSource == "positional"
    assert r1.shouldStart is False

    r2 = parse_command(["code"])
    assert isinstance(r2, RunCommand)
    assert r2.command == "chat"
    assert r2.mode == "code"
    assert r2.modeSource == "positional"
    assert r2.shouldStart is False

    r3 = parse_command(["--mode", "personal"])
    assert isinstance(r3, RunCommand)
    assert r3.command == "chat"
    assert r3.mode == "personal"
    assert r3.modeSource == "option"
    assert r3.shouldStart is False

def test_positional_message_starts():
    result = parse_command(["Document", "the", "API"])
    assert isinstance(result, RunCommand)
    assert result.command == "chat"
    assert result.mode == "code"
    assert result.modeSource == "default"
    assert result.userMessage == "Document the API"
    assert result.shouldStart is True

def test_mode_after_flag():
    r1 = parse_command(["--print", "code", "--update"])
    assert isinstance(r1, RunCommand)
    assert r1.command == "update"
    assert r1.mode == "code"
    assert r1.modeSource == "positional"
    assert r1.userMessage is None

    r2 = parse_command(["--update", "personal"])
    assert isinstance(r2, RunCommand)
    assert r2.command == "update"
    assert r2.mode == "personal"
    assert r2.modeSource == "positional"
    assert r2.userMessage is None

def test_mode_after_flag_satisfies_init():
    r = parse_command(["--print", "code", "--init"])
    assert isinstance(r, RunCommand)
    assert r.command == "init"
    assert r.mode == "code"

def test_mode_promoted_once():
    r = parse_command(["--update", "personal", "code", "docs"])
    assert isinstance(r, RunCommand)
    assert r.mode == "personal"
    assert r.userMessage == "code docs"

def test_mode_after_explicit_mode_stays_msg():
    r = parse_command(["--mode", "code", "personal", "notes"])
    assert isinstance(r, RunCommand)
    assert r.mode == "code"
    assert r.modeSource == "option"
    assert r.userMessage == "personal notes"

def test_mode_word_after_msg_stays_msg():
    r = parse_command(["document", "personal", "paths"])
    assert isinstance(r, RunCommand)
    assert r.mode == "code"
    assert r.modeSource == "default"
    assert r.userMessage == "document personal paths"

def test_personal_init_starts():
    r = parse_command(["personal", "--init"])
    assert isinstance(r, RunCommand)
    assert r.command == "init"
    assert r.mode == "personal"
    assert r.shouldStart is True

def test_bare_init_defaults_code():
    r = parse_command(["--init"])
    assert isinstance(r, RunCommand)
    assert r.command == "init"
    assert r.mode == "code"
    assert r.modeSource == "default"
    assert r.shouldStart is True

def test_bare_update_defaults_code():
    r = parse_command(["--update"])
    assert isinstance(r, RunCommand)
    assert r.command == "update"
    assert r.mode == "code"
    assert r.modeSource == "default"
    assert r.shouldStart is True

def test_explicit_mode_overrides_oneshot_default():
    r1 = parse_command(["personal", "--init"])
    assert isinstance(r1, RunCommand)
    assert r1.command == "init"
    assert r1.mode == "personal"
    assert r1.modeSource == "positional"

    r2 = parse_command(["--update", "--mode", "personal"])
    assert isinstance(r2, RunCommand)
    assert r2.command == "update"
    assert r2.mode == "personal"
    assert r2.modeSource == "option"

def test_init_and_update_together_error():
    result = parse_command(["--init", "--update"])
    assert isinstance(result, ErrorCommand)
    assert result.exitCode == 1
    assert "cannot be used together" in result.message

def test_repeating_same_command_allowed():
    assert isinstance(parse_command(["personal", "--init", "--init"]), RunCommand)

def test_print_with_message_runs():
    r = parse_command(["-p", "hello"])
    assert isinstance(r, RunCommand)
    assert r.print is True
    assert r.userMessage == "hello"
    assert r.shouldStart is True

def test_print_with_explicit_init_valid():
    r = parse_command(["personal", "--print", "--init"])
    assert isinstance(r, RunCommand)
    assert r.print is True
    assert r.command == "init"

def test_print_nothing_to_run_error():
    result = parse_command(["-p"])
    assert isinstance(result, ErrorCommand)
    assert "requires a message" in result.message

def test_model_id_space_separated():
    r = parse_command(["--modelId", "claude-opus-4-8"])
    assert isinstance(r, RunCommand)
    assert r.modelId == "claude-opus-4-8"

def test_model_id_alias():
    r = parse_command(["--model-id", "gpt-5.5"])
    assert isinstance(r, RunCommand)
    assert r.modelId == "gpt-5.5"

def test_model_id_equals():
    r = parse_command(["--modelId=z-ai/glm-5.2"])
    assert isinstance(r, RunCommand)
    assert r.modelId == "z-ai/glm-5.2"

def test_model_id_versioned():
    r = parse_command(["--modelId", "claude-haiku-4-5@20251001"])
    assert isinstance(r, RunCommand)
    assert r.modelId == "claude-haiku-4-5@20251001"

def test_model_id_missing_val_error():
    result = parse_command(["--modelId"])
    assert isinstance(result, ErrorCommand)
    assert "requires a model ID" in result.message

def test_model_id_following_flag_error():
    result = parse_command(["--modelId", "--init"])
    assert isinstance(result, ErrorCommand)
    assert "requires a model ID" in result.message

def test_model_id_invalid_error():
    result = parse_command(["--modelId", "http://evil"])
    assert isinstance(result, ErrorCommand)
    assert "Invalid model ID" in result.message

def test_model_id_invalid_equals_error():
    assert isinstance(parse_command(["--modelId="]), ErrorCommand)

def test_unknown_flag_error():
    result = parse_command(["--nope"])
    assert isinstance(result, ErrorCommand)
    assert "Unknown option" in result.message

def test_dry_run_rejected_outside_dev():
    result = parse_command(["--dry-run"])
    assert isinstance(result, ErrorCommand)
    assert "Unknown option" in result.message

def test_dry_run_accepted_in_dev():
    os.environ["OPENWIKI_DEV"] = "1"
    r = parse_command(["personal", "--dry-run", "--init"])
    assert isinstance(r, RunCommand)
    assert r.dryRun is True
    assert r.command == "init"

def test_should_run_non_interactively():
    assert should_run_non_interactively(parse_command(["personal", "--init"]), False) is True
    assert should_run_non_interactively(parse_command(["--update"]), False) is True
    assert should_run_non_interactively(parse_command(["Document the API"]), False) is True
    assert should_run_non_interactively(parse_command(["personal", "--init"]), True) is False
    assert should_run_non_interactively(parse_command(["personal", "--init", "--print"]), True) is True
    assert should_run_non_interactively(parse_command(["personal", "--init", "--print"]), False) is True
    assert should_run_non_interactively(parse_command([]), False) is False
    assert should_run_non_interactively(parse_command([]), True) is False

def test_should_run_non_interactively_negatives():
    os.environ["OPENWIKI_DEV"] = "1"
    assert should_run_non_interactively(parse_command(["--dry-run", "--init"]), False) is False
    assert should_run_non_interactively(parse_command(["--help"]), False) is False
    assert should_run_non_interactively(parse_command(["--nope"]), False) is False

def test_cron_list():
    r = parse_command(["cron", "list"])
    assert isinstance(r, CronCommand)
    assert r.action == "list"
    assert r.target is None

def test_cron_pause_instance_rejected():
    assert isinstance(parse_command(["cron", "pause", "web-search-1"]), ErrorCommand)

def test_cron_resume_instance_rejected():
    assert isinstance(parse_command(["cron", "resume", "web-search-1"]), ErrorCommand)

def test_cron_delete_instance_rejected():
    assert isinstance(parse_command(["cron", "delete", "web-search-1"]), ErrorCommand)

def test_cron_pause_all_accepted():
    r = parse_command(["cron", "pause", "all"])
    assert isinstance(r, CronCommand)
    assert r.action == "pause"
    assert r.target == "all"

def test_cron_pause_no_target():
    assert isinstance(parse_command(["cron", "pause"]), ErrorCommand)

def test_cron_pause_extra_args():
    assert isinstance(parse_command(["cron", "pause", "all", "extra"]), ErrorCommand)
