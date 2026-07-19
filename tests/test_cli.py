import pytest
import sys
from unittest import mock
from openwiki_py.cli import async_main

@pytest.mark.asyncio
async def test_help_option_outputs_help_text():
    stdout_write = mock.MagicMock()
    with mock.patch.object(sys.stdout, "write", stdout_write):
        exit_code = await async_main(["openwiki", "--help"])
        assert exit_code == 0
        assert stdout_write.called
        args_list = [call[0][0] for call in stdout_write.call_args_list]
        help_text = "".join(args_list)
        assert "Usage" in help_text
        assert "openwiki" in help_text

@pytest.mark.asyncio
async def test_error_command_returns_non_zero_exit_code():
    stderr_write = mock.MagicMock()
    with mock.patch.object(sys.stderr, "write", stderr_write):
        exit_code = await async_main(["openwiki", "--mode", "invalid_mode"])
        assert exit_code == 1
        assert stderr_write.called
        assert "mode" in stderr_write.call_args[0][0]

@pytest.mark.asyncio
async def test_dispatches_to_print_mode_execution():
    with mock.patch("openwiki_py.cli.load_openwiki_env") as mock_load_env:
        with mock.patch("openwiki_py.cli.resolve_startup_command") as mock_resolve_startup:
            with mock.patch("openwiki_py.cli.should_run_non_interactively", return_value=True):
                with mock.patch("openwiki_py.cli.run_print_command", return_value=42) as mock_run_print:
                    from openwiki_py.commands import RunCommand
                    cmd = RunCommand(
                        command="update",
                        dryRun=False,
                        mode="personal",
                        modeSource="default",
                        modelId=None,
                        print=True,
                        shouldStart=True,
                        userMessage=None,
                        telemetryFile=None,
                    )
                    mock_resolve_startup.return_value = cmd
                    exit_code = await async_main(["openwiki", "--update", "--print"])
                    assert exit_code == 42
                    mock_run_print.assert_called_once_with(cmd)
                    mock_load_env.assert_called_once()

@pytest.mark.asyncio
async def test_dispatches_to_migrate_mode_execution():
    with mock.patch("openwiki_py.cli.load_openwiki_env") as mock_load_env:
        with mock.patch("openwiki_py.cli.resolve_startup_command") as mock_resolve_startup:
            with mock.patch("openwiki_py.cli.run_migrate_command", return_value=99) as mock_run_migrate:
                from openwiki_py.commands import MigrateCommand
                cmd = MigrateCommand(dryRun=True, modelId="gpt-4o")
                mock_resolve_startup.return_value = cmd
                exit_code = await async_main(["openwiki", "migrate", "--dry-run", "--model-id", "gpt-4o"])
                assert exit_code == 99
                mock_run_migrate.assert_called_once_with(cmd)
                mock_load_env.assert_called_once()

def test_parses_migrate_command():
    from openwiki_py.commands import parse_command, MigrateCommand
    cmd = parse_command(["migrate", "--dry-run", "--modelId", "gpt-4o"])
    assert isinstance(cmd, MigrateCommand)
    assert cmd.dryRun is True
    assert cmd.modelId == "gpt-4o"
