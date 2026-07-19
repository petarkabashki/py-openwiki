import os
import pytest
from unittest import mock
from textual.widgets import RichLog, Input, Label
from openwiki_py.commands import RunCommand
from openwiki_py.tui.app import OpenWikiApp
from openwiki_py.tui.widgets import TuiHeader, ChatInput
from openwiki_py.tui.menus import SelectionMenu
from openwiki_py.tui.onboarding.screens import OnboardingScreen

@pytest.fixture
def run_cmd():
    return RunCommand(
        command="update",
        dryRun=False,
        mode="personal",
        modeSource="default",
        modelId="gpt-4o",
        print=False,
        shouldStart=True,
        userMessage=None,
        telemetryFile=None,
    )

@pytest.mark.asyncio
async def test_tui_app_mounts_widgets(run_cmd):
    # Mock credentials setup so it bypasses onboarding and loads dashboard
    with mock.patch("openwiki_py.credentials.needs_credential_setup", return_value=False):
        app = OpenWikiApp(run_cmd)
        async with app.run_test() as pilot:
            header = app.query_one(TuiHeader)
            assert header.model_id == "gpt-4o"
            
            chat_input = app.query_one(ChatInput)
            assert chat_input is not None
            input_widget = chat_input.query_one(Input)
            assert input_widget.suggester is not None
            
            # Verify suggestion functionality
            suggestion = await input_widget.suggester.get_suggestion("/h")
            assert suggestion == "/help"
            
            await pilot.press("q")

@pytest.mark.asyncio
async def test_tui_help_slash_command(run_cmd):
    with mock.patch("openwiki_py.credentials.needs_credential_setup", return_value=False):
        app = OpenWikiApp(run_cmd)
        async with app.run_test() as pilot:
            input_widget = app.query_one(Input)
            input_widget.focus()
            
            # Type "/help" key-by-key
            for char in "/help":
                await pilot.press(char)
            await pilot.press("enter")
            await pilot.pause()
            
            log = app.query_one(RichLog)
            assert any("Available Slash Commands:" in line.text for line in log.lines)
            await pilot.press("q")

@pytest.mark.asyncio
async def test_tui_clear_slash_command(run_cmd):
    with mock.patch("openwiki_py.credentials.needs_credential_setup", return_value=False):
        app = OpenWikiApp(run_cmd)
        async with app.run_test() as pilot:
            input_widget = app.query_one(Input)
            input_widget.focus()
            
            # Type "/clear" key-by-key
            for char in "/clear":
                await pilot.press(char)
            await pilot.press("enter")
            await pilot.pause()
            
            log = app.query_one(RichLog)
            assert any("history cleared" in line.text for line in log.lines)
            await pilot.press("q")

@pytest.mark.asyncio
async def test_tui_provider_selection_menu(run_cmd):
    with mock.patch("openwiki_py.credentials.needs_credential_setup", return_value=False):
        app = OpenWikiApp(run_cmd)
        async with app.run_test() as pilot:
            input_widget = app.query_one(Input)
            input_widget.focus()
            
            # Type "/provider" key-by-key
            for char in "/provider":
                await pilot.press(char)
            await pilot.press("enter")
            await pilot.pause()
            
            # Verify selection menu is mounted
            menu = app.query_one(SelectionMenu)
            assert menu is not None
            assert menu.title_text == "Select Model Provider"
            
            # Select first option (openai) by pressing Enter
            await pilot.press("enter")
            await pilot.pause()
            
            # Verify menu is unmounted
            with pytest.raises(Exception):
                app.query_one(SelectionMenu)
                
            assert app.provider == "openai"
            await pilot.press("q")

@pytest.mark.asyncio
async def test_onboarding_screen_flow(run_cmd):
    # Clear env so onboarding is forced
    with mock.patch.dict(os.environ, {}, clear=True):
        with mock.patch("openwiki_py.credentials.needs_credential_setup", return_value=True):
            app = OpenWikiApp(run_cmd)
            async with app.run_test() as pilot:
                # Check OnboardingScreen is active on the screen stack
                assert isinstance(app.screen, OnboardingScreen)
                
                # Check we start at Step 1
                title = app.screen.query_one("#step-title", Label)
                assert "Step 1" in str(title.render())
                
                # Select personal mode by clicking Next button
                await pilot.click("#btn-next")
                await pilot.pause()
                
                # Check we moved to Step 2
                title = app.screen.query_one("#step-title", Label)
                assert "Step 2" in str(title.render())
                
                await pilot.press("q")

@pytest.mark.asyncio
async def test_ingestion_screen_flow(run_cmd):
    from openwiki_py.tui.onboarding.ingestion import IngestionScreen
    # Override command to mode="personal"
    run_cmd.mode = "personal"
    app = OpenWikiApp(run_cmd)
    async with app.run_test() as pilot:
        screen = IngestionScreen()
        await app.push_screen(screen)
        await pilot.pause()
        
        assert isinstance(app.screen, IngestionScreen)
        title = app.screen.query_one("#ingestion-title", Label)
        assert "INGESTION CONFIGURATION" in str(title.render())
        await pilot.press("q")

@pytest.mark.asyncio
async def test_oauth_login_screen_flow(run_cmd):
    from openwiki_py.tui.onboarding.oauth import OAuthLoginScreen
    app = OpenWikiApp(run_cmd)
    async with app.run_test() as pilot:
        screen = OAuthLoginScreen(provider_id="slack")
        # Stub the background server to avoid port conflict during test
        with mock.patch.object(screen, "run_background_server"):
            await app.push_screen(screen)
            await pilot.pause()
            
            assert isinstance(app.screen, OAuthLoginScreen)
            title = app.screen.query_one("#oauth-title", Label)
            assert "OAUTH AUTHENTICATION: SLACK" in str(title.render())
            await pilot.press("q")
