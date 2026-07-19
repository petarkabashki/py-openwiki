import os
import sys
import asyncio
import subprocess
import shutil
from pathlib import Path

# Add src/ to path so we load local openwiki_py
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "src"))

from openwiki_py.commands import RunCommand
from openwiki_py.tui.app import OpenWikiApp
from openwiki_py.env import read_openwiki_env, save_openwiki_env, openwiki_env_path
from openwiki_py.tui.widgets import TuiHeader
from openwiki_py.tui.chat import ChatMessage
from textual.widgets import RichLog, Input

SCREENSHOTS_DIR = Path(__file__).parent / "screenshots" / "manual"
SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)

def get_keyring_secret():
    try:
        res = subprocess.run(
            ["secret-tool", "lookup", "provider", "cliproxyapi", "key", "api_key"],
            capture_output=True, text=True, check=True
        )
        return res.stdout.strip()
    except Exception as e:
        print(f"Error: Failed to fetch API key from keyring. Make sure it is stored. Details: {e}")
        return None

async def main():
    print("=== STARTING MANUAL TUI LOCAL API TEST ===")
    
    # 1. Fetch key
    api_key = get_keyring_secret()
    if not api_key:
        sys.exit(1)

    # 2. Backup existing .env file
    env_backup_path = Path(str(openwiki_env_path) + ".bak")
    backup_exists = openwiki_env_path.exists()
    if backup_exists:
        print("Backing up existing ~/.openwiki/.env configuration...")
        shutil.copy2(openwiki_env_path, env_backup_path)

    try:
        # 3. Test Persistence: Save config updates
        print("Saving test configuration to ~/.openwiki/.env...")
        config_updates = {
            "OPENWIKI_PROVIDER": "openai-compatible",
            "OPENAI_COMPATIBLE_BASE_URL": "http://127.0.0.1:8317/v1",
            "OPENAI_COMPATIBLE_API_KEY": api_key,
            "OPENWIKI_MODEL_ID": "gemini-3-flash-agent",
        }
        await save_openwiki_env(config_updates)

        # 4. Verify Persistence
        saved_env = await read_openwiki_env()
        for key, expected_val in config_updates.items():
            assert saved_env.get(key) == expected_val, f"Verification failed for key {key}!"
        print("✓ Persistence check passed! Config successfully written and verified.")

        # 5. Build Run Command
        run_cmd = RunCommand(
            command="chat",
            dryRun=False,
            mode="personal",
            modeSource="default",
            modelId="gemini-3-flash-agent",
            print=False,
            shouldStart=True,
            userMessage=None,
            telemetryFile=None,
        )

        # Setup environment variables for app execution
        for key, val in config_updates.items():
            os.environ[key] = val

        # 6. Boot App and test interactive chat
        print("Launching TUI OpenWikiApp with 'gemini-3-flash-agent'...")
        app = OpenWikiApp(run_cmd)
        
        async with app.run_test() as pilot:
            await pilot.pause(0.5)
            
            # Verify Header displays correct model
            header = app.query_one(TuiHeader)
            assert header.model_id == "gemini-3-flash-agent"
            print("✓ TUI header correctly displays active model: gemini-3-flash-agent")
            
            # Type question
            input_widget = app.query_one(Input)
            input_widget.focus()
            
            test_prompt = "What is the capital of France?"
            print(f"Sending test prompt: '{test_prompt}'")
            for char in test_prompt:
                await pilot.press(char)
            await pilot.press("enter")
            
            # Wait for local model response stream (8 seconds)
            print("Waiting for local LLM response stream...")
            await pilot.pause(8.0)
            
            # Check chat history for conversation text
            chat_messages = app.query(ChatMessage)
            chat_text = "\n".join(msg.text_content for msg in chat_messages)
            
            # Check debug log history
            log = app.query_one(RichLog)
            log_text = "\n".join(line.text for line in log.lines)
            
            print("--- Captured TUI Conversation ---")
            print(chat_text)
            print("---------------------------------")
            
            # Assert response contains "paris" (case-insensitive)
            assert "paris" in chat_text.lower(), f"Response did not mention 'Paris'. Captured conversation:\n{chat_text}\n\nDebug log:\n{log_text}"
            print("✓ Capital of France question successfully answered by model!")

            # Save screenshot
            screenshot_path = SCREENSHOTS_DIR / "manual_gemini_3.5_flash_response.svg"
            app.save_screenshot(str(screenshot_path))
            print(f"✓ Screenshot saved to: {screenshot_path}")
            
            # Quit TUI
            await pilot.press("q")

    except Exception as e:
        print(f"❌ Test scenario failed: {e}")
        # Re-raise to print stack trace
        raise e

    finally:
        # 7. Restore configuration backup
        if backup_exists:
            print("Restoring original ~/.openwiki/.env configuration...")
            shutil.move(env_backup_path, openwiki_env_path)
        elif openwiki_env_path.exists():
            print("Cleaning up temporary test ~/.openwiki/.env...")
            openwiki_env_path.unlink()
            
        print("=== MANUAL TEST SCENARIO FINISHED ===")

if __name__ == "__main__":
    asyncio.run(main())
