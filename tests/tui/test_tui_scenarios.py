import os
import sys
import pytest
import subprocess
from unittest import mock
from pathlib import Path
from textual.widgets import RichLog, Input, Label

from openwiki_py.commands import RunCommand
from openwiki_py.tui.app import OpenWikiApp
from openwiki_py.tui.widgets import TuiHeader, ChatInput
from openwiki_py.tui.menus import SelectionMenu
from openwiki_py.tui.onboarding.screens import OnboardingScreen

SCREENSHOTS_DIR = Path(__file__).parent / "screenshots"

@pytest.fixture(autouse=True)
def ensure_screenshots_dir():
    SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)

@pytest.fixture(autouse=True)
def isolated_tui_env(tmp_path):
    temp_dir = tmp_path / ".openwiki"
    temp_env_path = temp_dir / ".env"
    temp_onboarding = temp_dir / "onboarding.json"
    temp_instructions = temp_dir / "INSTRUCTIONS.md"
    temp_connectors = temp_dir / "connectors"
    temp_wiki = temp_dir / "wiki"
    temp_skills = temp_dir / "skills"
    
    # Ensure directory exists
    temp_dir.mkdir(parents=True, exist_ok=True)
    
    with mock.patch("openwiki_py.env.openwiki_env_dir", temp_dir), \
         mock.patch("openwiki_py.env.openwiki_env_path", temp_env_path), \
         mock.patch("openwiki_py.openwiki_home.openwiki_home_dir", temp_dir), \
         mock.patch("openwiki_py.openwiki_home.openwiki_connectors_dir", temp_connectors), \
         mock.patch("openwiki_py.openwiki_home.openwiki_local_wiki_dir", temp_wiki), \
         mock.patch("openwiki_py.openwiki_home.openwiki_skills_dir", temp_skills), \
         mock.patch("openwiki_py.onboarding.openwiki_onboarding_path", temp_onboarding), \
         mock.patch("openwiki_py.onboarding.openwiki_instructions_path", temp_instructions):
        yield temp_dir

@pytest.fixture
def run_cmd():
    return RunCommand(
        command="chat",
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
    with mock.patch("openwiki_py.credentials.needs_credential_setup", return_value=False):
        app = OpenWikiApp(run_cmd)
        async with app.run_test() as pilot:
            header = app.query_one(TuiHeader)
            assert header.model_id == "gpt-4o"
            
            chat_input = app.query_one(ChatInput)
            assert chat_input is not None
            
            # Save screenshot
            screenshot_path = SCREENSHOTS_DIR / "dashboard_mount.svg"
            app.save_screenshot(str(screenshot_path))
            assert screenshot_path.exists()
            
            await pilot.press("q")

@pytest.mark.asyncio
async def test_tui_help_slash_command(run_cmd):
    with mock.patch("openwiki_py.credentials.needs_credential_setup", return_value=False):
        app = OpenWikiApp(run_cmd)
        async with app.run_test() as pilot:
            input_widget = app.query_one(Input)
            input_widget.focus()
            
            for char in "/help":
                await pilot.press(char)
            await pilot.press("enter")
            await pilot.pause(0.5)
            
            log = app.query_one(RichLog)
            assert any("Available Slash Commands:" in line.text for line in log.lines)
            
            # Save screenshot
            screenshot_path = SCREENSHOTS_DIR / "help_command.svg"
            app.save_screenshot(str(screenshot_path))
            assert screenshot_path.exists()
            
            await pilot.press("q")

@pytest.mark.asyncio
async def test_tui_clear_slash_command(run_cmd):
    with mock.patch("openwiki_py.credentials.needs_credential_setup", return_value=False):
        app = OpenWikiApp(run_cmd)
        async with app.run_test() as pilot:
            input_widget = app.query_one(Input)
            input_widget.focus()
            
            for char in "/clear":
                await pilot.press(char)
            await pilot.press("enter")
            await pilot.pause(0.5)
            
            log = app.query_one(RichLog)
            assert any("history cleared" in line.text for line in log.lines)
            
            # Save screenshot
            screenshot_path = SCREENSHOTS_DIR / "clear_command.svg"
            app.save_screenshot(str(screenshot_path))
            assert screenshot_path.exists()
            
            await pilot.press("q")

@pytest.mark.asyncio
async def test_tui_provider_selection_menu(run_cmd):
    with mock.patch("openwiki_py.credentials.needs_credential_setup", return_value=False):
        app = OpenWikiApp(run_cmd)
        async with app.run_test() as pilot:
            input_widget = app.query_one(Input)
            input_widget.focus()
            
            for char in "/provider":
                await pilot.press(char)
            await pilot.press("enter")
            await pilot.pause(0.5)
            
            menu = app.query_one(SelectionMenu)
            assert menu is not None
            assert menu.title_text == "Select Model Provider"
            
            # Save screenshot with menu open
            screenshot_path = SCREENSHOTS_DIR / "provider_menu.svg"
            app.save_screenshot(str(screenshot_path))
            assert screenshot_path.exists()
            
            await pilot.press("enter")
            await pilot.pause(0.2)
            assert app.provider == "openai"
            await pilot.press("q")

@pytest.mark.asyncio
async def test_onboarding_screen_flow(run_cmd):
    with mock.patch.dict(os.environ, {}, clear=True):
        with mock.patch("openwiki_py.credentials.needs_credential_setup", return_value=True):
            app = OpenWikiApp(run_cmd)
            async with app.run_test(size=(120, 60)) as pilot:
                assert isinstance(app.screen, OnboardingScreen)
                
                title = app.screen.query_one("#step-title", Label)
                assert "Step 1" in str(title.render())
                
                # Save onboarding step 1 screenshot
                screenshot_path1 = SCREENSHOTS_DIR / "onboarding_step1.svg"
                app.save_screenshot(str(screenshot_path1))
                assert screenshot_path1.exists()
                
                await pilot.click("#btn-next")
                await pilot.pause(0.2)
                
                title = app.screen.query_one("#step-title", Label)
                assert "Step 2" in str(title.render())
                
                # Save onboarding step 2 screenshot
                screenshot_path2 = SCREENSHOTS_DIR / "onboarding_step2.svg"
                app.save_screenshot(str(screenshot_path2))
                assert screenshot_path2.exists()
                
                await pilot.press("q")

@pytest.mark.asyncio
async def test_ingestion_screen_flow(run_cmd):
    from openwiki_py.tui.onboarding.ingestion import IngestionScreen
    run_cmd.mode = "personal"
    app = OpenWikiApp(run_cmd)
    async with app.run_test() as pilot:
        screen = IngestionScreen()
        await app.push_screen(screen)
        await pilot.pause(0.2)
        
        assert isinstance(app.screen, IngestionScreen)
        title = app.screen.query_one("#ingestion-title", Label)
        assert "INGESTION CONFIGURATION" in str(title.render())
        
        # Save screenshot
        screenshot_path = SCREENSHOTS_DIR / "ingestion_screen.svg"
        app.save_screenshot(str(screenshot_path))
        assert screenshot_path.exists()
        
        await pilot.press("q")

@pytest.mark.asyncio
async def test_oauth_login_screen_flow(run_cmd):
    from openwiki_py.tui.onboarding.oauth import OAuthLoginScreen
    app = OpenWikiApp(run_cmd)
    async with app.run_test() as pilot:
        screen = OAuthLoginScreen(provider_id="slack")
        with mock.patch.object(screen, "run_background_server"):
            await app.push_screen(screen)
            await pilot.pause(0.2)
            
            assert isinstance(app.screen, OAuthLoginScreen)
            title = app.screen.query_one("#oauth-title", Label)
            assert "OAUTH AUTHENTICATION: SLACK" in str(title.render())
            
            # Save screenshot
            screenshot_path = SCREENSHOTS_DIR / "oauth_login_slack.svg"
            app.save_screenshot(str(screenshot_path))
            assert screenshot_path.exists()
            
            await pilot.press("q")

@pytest.mark.asyncio
async def test_local_openai_compatible_endpoint_screenshot():
    try:
        res = subprocess.run(
            ["secret-tool", "lookup", "provider", "cliproxyapi", "key", "api_key"],
            capture_output=True, text=True, check=True
        )
        api_key = res.stdout.strip()
    except Exception:
        pytest.skip("CLIProxyAPI key not available in keyring. Skipping local endpoint test.")

    env_updates = {
        "OPENWIKI_PROVIDER": "openai-compatible",
        "OPENAI_COMPATIBLE_BASE_URL": "http://127.0.0.1:8317/v1",
        "OPENAI_COMPATIBLE_API_KEY": api_key,
        "OPENWIKI_MODEL_ID": "gpt-4o"
    }
    
    with mock.patch.dict(os.environ, env_updates):
        with mock.patch("openwiki_py.credentials.needs_credential_setup", return_value=False):
            run_cmd = RunCommand(
                command="chat",
                dryRun=False,
                mode="personal",
                modeSource="default",
                modelId="gpt-4o",
                print=False,
                shouldStart=True,
                userMessage=None,
                telemetryFile=None,
            )
            app = OpenWikiApp(run_cmd)
            async with app.run_test() as pilot:
                await pilot.pause(0.2)
                
                # Send a test hello message
                for char in "hello":
                    await pilot.press(char)
                await pilot.press("enter")
                
                # Wait for response (up to 3 seconds for local endpoint)
                await pilot.pause(3.0)
                
                screenshot_path = SCREENSHOTS_DIR / "local_openai_compatible_run.svg"
                app.save_screenshot(str(screenshot_path))
                assert screenshot_path.exists()
                
                await pilot.press("q")

@pytest.mark.asyncio
async def test_tui_slash_model_update_persistence(run_cmd):
    with mock.patch("openwiki_py.credentials.needs_credential_setup", return_value=False):
        app = OpenWikiApp(run_cmd)
        async with app.run_test(size=(120, 60)) as pilot:
            input_widget = app.query_one(Input)
            input_widget.focus()
            
            # Set value directly and submit
            input_widget.value = "/model gemini-2.5-pro"
            await pilot.press("enter")
            await pilot.pause(0.5)
            
            # 1. Assert header displays new model
            header = app.query_one(TuiHeader)
            assert header.model_id == "gemini-2.5-pro"
            
            # 2. Assert log records the model switch
            log = app.query_one(RichLog)
            assert any("Model switched to: gemini-2.5-pro" in line.text for line in log.lines)
            
            # 3. Assert value is persisted to the mocked .env
            from openwiki_py.env import read_openwiki_env
            saved_env = await read_openwiki_env()
            assert saved_env.get("OPENWIKI_MODEL_ID") == "gemini-2.5-pro"
            
            # Save screenshot
            screenshot_path = SCREENSHOTS_DIR / "slash_model_update.svg"
            app.save_screenshot(str(screenshot_path))
            assert screenshot_path.exists()
            
            await pilot.press("q")

@pytest.mark.asyncio
async def test_tui_slash_api_key_masked_persistence(run_cmd):
    with mock.patch("openwiki_py.credentials.needs_credential_setup", return_value=False):
        app = OpenWikiApp(run_cmd)
        async with app.run_test(size=(120, 60)) as pilot:
            input_widget = app.query_one(Input)
            input_widget.focus()
            
            # 1. Trigger API key prompt
            input_widget.value = "/api-key"
            await pilot.press("enter")
            await pilot.pause(0.2)
            
            # Assert input is in password mode
            assert input_widget.password is True
            assert "Enter API key" in input_widget.placeholder
            
            # Save screenshot with masked prompt active
            screenshot_path_masked = SCREENSHOTS_DIR / "slash_api_key_masked.svg"
            app.save_screenshot(str(screenshot_path_masked))
            assert screenshot_path_masked.exists()
            
            # 2. Enter value
            input_widget.value = "sk-mock-provider-key-abc"
            await pilot.press("enter")
            await pilot.pause(0.5)
            
            # Assert input restores to default
            assert input_widget.password is False
            
            # Assert environment is updated
            from openwiki_py.constants import getProviderApiKeyEnvKey
            env_key = getProviderApiKeyEnvKey(app.provider)
            assert os.environ.get(env_key) == "sk-mock-provider-key-abc"
            
            # Assert persisted to mocked .env file
            from openwiki_py.env import read_openwiki_env
            saved_env = await read_openwiki_env()
            assert saved_env.get(env_key) == "sk-mock-provider-key-abc"
            
            await pilot.press("q")

@pytest.mark.asyncio
async def test_tui_onboarding_to_ingestion_complete(run_cmd):
    # Enable onboarding setup mode
    with mock.patch("openwiki_py.credentials.needs_credential_setup", return_value=True):
        app = OpenWikiApp(run_cmd)
        async with app.run_test(size=(120, 60)) as pilot:
            # 1. Assert OnboardingScreen is active
            assert isinstance(app.screen, OnboardingScreen)
            
            # Step 1: Run Mode (ListView)
            # Default highlight is index 0 ("personal"). Press next.
            await pilot.click("#btn-next")
            await pilot.pause(0.2)
            
            # Step 2: Provider (ListView)
            # Default highlight is index 0 ("openai"). Press next.
            await pilot.click("#btn-next")
            await pilot.pause(0.2)
            
            # Step 3: API Key (Input)
            # Set value directly and press next.
            input_el = app.screen.query_one("#onboarding-input", Input)
            input_el.value = "sk-onboarding-test-key"
            await pilot.click("#btn-next")
            await pilot.pause(0.2)
            
            # Step 4: Model (ListView)
            # Default highlight is index 0. Press next.
            await pilot.click("#btn-next")
            await pilot.pause(0.2)
            
            # Step 5: LangSmith (Input)
            # Leave empty and press next.
            await pilot.click("#btn-next")
            await pilot.pause(0.5)
            
            # 2. Assert transition to IngestionScreen
            from openwiki_py.tui.onboarding.ingestion import IngestionScreen
            assert isinstance(app.screen, IngestionScreen)
            
            # Click Complete on IngestionScreen to finish setup
            await pilot.click("#btn-ingestion-save")
            await pilot.pause(0.2)
            
            # 3. Assert config files are persisted correctly
            from openwiki_py.env import read_openwiki_env
            from openwiki_py.onboarding import read_openwiki_onboarding_config
            
            saved_env = await read_openwiki_env()
            assert saved_env.get("OPENAI_API_KEY") == "sk-onboarding-test-key"
            assert saved_env.get("OPENWIKI_PROVIDER") == "openai"
            
            onboarding_config = await read_openwiki_onboarding_config()
            assert onboarding_config.get("completedAt") is not None
            assert onboarding_config.get("wikiGoal") is not None
            assert onboarding_config.get("modeId") == "personal"
            
            # Save final screenshot
            screenshot_path = SCREENSHOTS_DIR / "onboarding_ingestion_complete.svg"
            app.save_screenshot(str(screenshot_path))
            assert screenshot_path.exists()
            
            await pilot.press("q")

@pytest.mark.asyncio
async def test_tui_run_failure_renders_error_message(run_cmd):
    # Mock run_agent_in_worker to throw an exception
    with mock.patch("openwiki_py.tui.workers.run_agent_in_worker", side_effect=ValueError("Gateway connection timeout 502")):
        with mock.patch("openwiki_py.credentials.needs_credential_setup", return_value=False):
            app = OpenWikiApp(run_cmd)
            async with app.run_test() as pilot:
                # Type a user message to trigger run
                input_widget = app.query_one(Input)
                input_widget.focus()
                input_widget.value = "Why is the sky blue?"
                await pilot.press("enter")
                await pilot.pause(0.5)
                
                # Check that ChatHistory contains the error ChatMessage
                from openwiki_py.tui.chat import ChatMessage
                messages = app.query(ChatMessage)
                error_messages = [msg for msg in messages if msg.sender == "error"]
                assert len(error_messages) == 1
                assert "Gateway connection timeout 502" in error_messages[0].text_content
                
                # Verify screenshot
                screenshot_path = SCREENSHOTS_DIR / "agent_run_failure_rendered.svg"
                app.save_screenshot(str(screenshot_path))
                assert screenshot_path.exists()
                
                await pilot.press("q")

@pytest.mark.asyncio
async def test_tui_onboarding_scroll_behavior(run_cmd):
    # Enable onboarding setup mode
    with mock.patch("openwiki_py.credentials.needs_credential_setup", return_value=True):
        app = OpenWikiApp(run_cmd)
        # Use a tight layout height to verify scrollbar context
        async with app.run_test(size=(80, 20)) as pilot:
            from openwiki_py.tui.onboarding.screens import OnboardingScreen
            assert isinstance(app.screen, OnboardingScreen)
            
            # Assert onboarding-panel is a VerticalScroll
            from textual.containers import VerticalScroll
            panel = app.screen.query_one("#onboarding-panel")
            assert isinstance(panel, VerticalScroll)
            
            # Verify panel styles constraints
            assert panel.styles.max_height is not None
            
            # Save screenshot showing layout fitting in a tiny screen
            screenshot_path = SCREENSHOTS_DIR / "onboarding_scroll_behavior.svg"
            app.save_screenshot(str(screenshot_path))
            assert screenshot_path.exists()
            
            await pilot.press("q")

@pytest.mark.asyncio
async def test_tui_command_parameter_autocomplete(run_cmd):
    with mock.patch("openwiki_py.credentials.needs_credential_setup", return_value=False):
        app = OpenWikiApp(run_cmd)
        async with app.run_test() as pilot:
            input_widget = app.query_one(Input)
            
            # Test /provider command autocomplete
            input_widget.focus()
            input_widget.value = "/provider o"
            
            suggester = input_widget.suggester
            assert suggester is not None
            
            # Assert /provider o resolves to /provider openai
            res = await suggester.get_suggestion("/provider o")
            assert res == "/provider openai"
            
            # Assert /provider openr resolves to /provider openrouter
            res = await suggester.get_suggestion("/provider openr")
            assert res == "/provider openrouter"
            
            # Test /model autocomplete based on app's current provider
            app.provider = "openai"
            res = await suggester.get_suggestion("/model gp")
            assert res == "/model gpt-5.6-terra"
            
            # Switch provider and check updated model suggestions
            app.provider = "openrouter"
            res = await suggester.get_suggestion("/model openai/g")
            assert res == "/model openai/gpt-5.4-mini"
            
            # Save screenshot of empty chat input focused
            screenshot_path = SCREENSHOTS_DIR / "autocomplete_registered.svg"
            app.save_screenshot(str(screenshot_path))
            assert screenshot_path.exists()
            
            await pilot.press("q")

@pytest.mark.asyncio
async def test_tui_dynamic_ingestion_form_rendering(run_cmd):
    app = OpenWikiApp(run_cmd)
    async with app.run_test() as pilot:
        from openwiki_py.tui.onboarding.ingestion import IngestionScreen
        from textual.widgets import ListView, Input
        from textual.containers import Vertical
        screen = IngestionScreen()
        await app.push_screen(screen)
        
        assert isinstance(app.screen, IngestionScreen)
        
        list_view = screen.query_one("#connector-list", ListView)
        slack_index = -1
        for index, item in enumerate(list_view.children):
            if item.id == "slack":
                slack_index = index
                break
        assert slack_index != -1
        
        list_view.index = slack_index
        await pilot.press("enter")
        await pilot.pause(0.2)
        
        form = screen.query_one("#credentials-form", Vertical)
        assert form.visible is True
        
        token_input = form.query_one("#input-OPENWIKI_SLACK_USER_TOKEN", Input)
        assert token_input is not None
        token_input.value = "xoxb-test-token"
        
        await pilot.click("#btn-ingestion-save")
        await pilot.pause(0.2)
        
        assert screen.active_connector_id is None
        assert "slack" in screen.selected_connector_ids
        
        screenshot_path = SCREENSHOTS_DIR / "dynamic_ingestion_form.svg"
        app.save_screenshot(str(screenshot_path))
        assert screenshot_path.exists()
        
        await pilot.press("q")
