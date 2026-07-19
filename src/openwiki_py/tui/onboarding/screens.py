import os
from typing import Any, Dict, List, Optional, Callable, cast
from textual.screen import Screen
from textual.widgets import Label, Input, ListView, ListItem, Button, Footer
from textual.containers import Vertical, Horizontal
from textual.app import ComposeResult
from openwiki_py.credentials import ordered_setup_steps, PromptStep
from openwiki_py.constants import (
    OpenWikiProvider,
    SELECTABLE_OPENWIKI_PROVIDERS,
    getProviderLabel,
    getDefaultModelId,
    getProviderModelOptions,
    getProviderApiKeyEnvKey,
    getProviderSecretKeyEnvKey,
    getProviderBaseUrlEnvKey,
    getProviderRegionEnvKey,
    OPENWIKI_PROVIDER_ENV_KEY,
)
from openwiki_py.onboarding import save_openwiki_onboarding_config

class OnboardingScreen(Screen):
    CSS = """
    OnboardingScreen {
        background: #0d0e15;
        align: center middle;
    }
    
    Vertical#onboarding-panel {
        width: 70;
        height: auto;
        border: double #8257e5;
        background: #121214;
        padding: 2 4;
    }
    
    .onboarding-title {
        color: #a88df2;
        text-style: bold;
        margin-bottom: 1;
        content-align: center middle;
    }
    
    .onboarding-info {
        margin-bottom: 2;
        color: #e1e1e6;
        content-align: center middle;
    }
    
    Input#onboarding-input {
        background: #202024;
        color: #e1e1e6;
        border: solid #8257e5;
        margin-bottom: 2;
    }
    
    ListView#onboarding-list {
        background: #202024;
        border: solid #202024;
        margin-bottom: 2;
        height: auto;
        max-height: 12;
    }
    
    ListItem {
        padding: 0 1;
    }
    
    ListItem:focus {
        background: #8257e5;
        color: #ffffff;
    }
    
    Horizontal#onboarding-buttons {
        height: auto;
        align: center middle;
        margin-top: 1;
    }
    
    Button {
        margin: 0 1;
    }
    """

    def __init__(self, mode: str = "personal", on_complete: Optional[Callable[[Dict[str, Any]], None]] = None, **kwargs) -> None:
        super().__init__(**kwargs)
        self.mode = mode
        self.on_complete = on_complete
        self.provider: OpenWikiProvider = "openai"
        self.steps: List[PromptStep] = []
        self.step_index = 0
        self.temp_values: Dict[str, Any] = {}

    def compose(self) -> ComposeResult:
        with Vertical(id="onboarding-panel"):
            yield Label("", id="step-title", classes="onboarding-title")
            yield Label("", id="step-info", classes="onboarding-info")
            yield Input(placeholder="", id="onboarding-input")
            yield ListView(id="onboarding-list")
            with Horizontal(id="onboarding-buttons"):
                yield Button("Back", id="btn-back", variant="default")
                yield Button("Next", id="btn-next", variant="primary")
        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#onboarding-input", Input).visible = False
        self.query_one("#onboarding-list", ListView).visible = False
        self.steps = ordered_setup_steps(self.provider, self.mode, allow_mode_selection=True)
        self.step_index = 0
        self.render_step()

    def get_current_step(self) -> PromptStep:
        return self.steps[self.step_index]

    def render_step(self) -> None:
        step = self.get_current_step()
        title_label = self.query_one("#step-title", Label)
        info_label = self.query_one("#step-info", Label)
        input_widget = self.query_one("#onboarding-input", Input)
        list_widget = self.query_one("#onboarding-list", ListView)

        # Clear inputs
        input_widget.visible = False
        list_widget.visible = False
        list_widget.clear()

        # Update step details
        title_label.update(f"SETUP WIZARD: Step {self.step_index + 1} of {len(self.steps)}")

        if step == "run-mode":
            info_label.update("Select the operational mode for this OpenWiki installation:")
            list_widget.append(ListItem(Label("Personal Wiki (~/.openwiki/wiki)"), id="personal"))
            list_widget.append(ListItem(Label("Repository Code Mode"), id="code"))
            list_widget.visible = True
            list_widget.focus()
            
        elif step == "provider":
            info_label.update("Select the LLM provider to power the agent:")
            for p in SELECTABLE_OPENWIKI_PROVIDERS:
                list_widget.append(ListItem(Label(getProviderLabel(cast(OpenWikiProvider, p))), id=p))
            list_widget.visible = True
            list_widget.focus()
            
        elif step == "oauth-login":
            info_label.update(f"Authenticate to {getProviderLabel(self.provider)} via OAuth:")
            list_widget.append(ListItem(Label("Launch Browser Auth Login..."), id="oauth-launch"))
            list_widget.visible = True
            list_widget.focus()
            
        elif step == "api-key":
            env_key = getProviderApiKeyEnvKey(self.provider) or "API_KEY"
            info_label.update(f"Enter the API key for {getProviderLabel(self.provider)} (sets {env_key}):")
            input_widget.placeholder = "Pasted key values..."
            input_widget.password = True
            input_widget.value = self.temp_values.get("api-key", "")
            input_widget.visible = True
            input_widget.focus()

        elif step == "secret-key":
            env_key = getProviderSecretKeyEnvKey(self.provider) or "SECRET_KEY"
            info_label.update(f"Enter the Secret Access Key (sets {env_key}):")
            input_widget.placeholder = "Secret key value..."
            input_widget.password = True
            input_widget.value = self.temp_values.get("secret-key", "")
            input_widget.visible = True
            input_widget.focus()

        elif step == "base-url":
            env_key = getProviderBaseUrlEnvKey(self.provider) or "BASE_URL"
            info_label.update(f"Enter the Custom Base URL (sets {env_key}):")
            input_widget.placeholder = "e.g. http://localhost:8000/v1"
            input_widget.password = False
            input_widget.value = self.temp_values.get("base-url", "")
            input_widget.visible = True
            input_widget.focus()

        elif step == "region":
            env_key = getProviderRegionEnvKey(self.provider) or "AWS_REGION"
            info_label.update(f"Enter the AWS Region (sets {env_key}):")
            input_widget.placeholder = "e.g. us-east-1"
            input_widget.password = False
            input_widget.value = self.temp_values.get("region", "")
            input_widget.visible = True
            input_widget.focus()

        elif step == "model":
            info_label.update(f"Select the target model for {getProviderLabel(self.provider)}:")
            options = getProviderModelOptions(self.provider)
            for m in options:
                list_widget.append(ListItem(Label(m.label), id=m.id))
            list_widget.append(ListItem(Label("Custom Model ID..."), id="custom"))
            list_widget.visible = True
            list_widget.focus()

        elif step == "langsmith":
            info_label.update("Optional: Enter LangSmith API Key to enable execution tracing:")
            input_widget.placeholder = "LangSmith key (leave empty to skip)..."
            input_widget.password = True
            input_widget.value = self.temp_values.get("langsmith", "")
            input_widget.visible = True
            input_widget.focus()

        elif step == "code-repo-confirm":
            info_label.update("Confirm setup and initialize openwiki workflow files in the repository?")
            list_widget.append(ListItem(Label("Confirm and Initialize"), id="confirm"))
            list_widget.visible = True
            list_widget.focus()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        self.handle_next()

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        if event.item.id is not None:
            self.handle_next(event.item.id)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-back":
            self.handle_back()
        elif event.button.id == "btn-next":
            if self.query_one("#onboarding-input", Input).visible:
                self.handle_next()
            else:
                list_view = self.query_one("#onboarding-list", ListView)
                if list_view.highlighted_child:
                    self.handle_next(list_view.highlighted_child.id)
                elif list_view.index is not None and list_view.index < len(list_view.children):
                    self.handle_next(list_view.children[list_view.index].id)
                elif len(list_view.children) > 0:
                    self.handle_next(list_view.children[0].id)

    def handle_back(self) -> None:
        if self.step_index > 0:
            self.step_index -= 1
            self.render_step()
        else:
            self.dismiss(None)

    def handle_next(self, choice_value: Optional[str] = None) -> None:
        step = self.get_current_step()
        
        if step == "oauth-login" and choice_value == "oauth-launch":
            from openwiki_py.tui.onboarding.oauth import OAuthLoginScreen
            self.app.push_screen(
                OAuthLoginScreen(
                    provider_id=self.provider,
                    on_complete=self.handle_oauth_completion
                )
            )
            return

        # Collect value
        if choice_value is not None:
            val = choice_value
        else:
            val = self.query_one("#onboarding-input", Input).value.strip()

        # Update temp states
        self.temp_values[step] = val

        # Handle branch modifications
        if step == "run-mode":
            self.mode = val
            self.steps = ordered_setup_steps(self.provider, self.mode, allow_mode_selection=True)
        elif step == "provider":
            self.provider = cast(OpenWikiProvider, val)
            self.steps = ordered_setup_steps(self.provider, self.mode, allow_mode_selection=True)

        # Move forward
        if self.step_index < len(self.steps) - 1:
            self.step_index += 1
            self.render_step()
        else:
            # End of onboarding wizard
            self.save_and_complete()

    def handle_oauth_completion(self, code: Optional[str]) -> None:
        if code:
            self.handle_next(code)

    def save_and_complete(self) -> None:
        # Save credentials to env
        if "api-key" in self.temp_values:
            env_key = getProviderApiKeyEnvKey(self.provider)
            if env_key:
                os.environ[env_key] = self.temp_values["api-key"]

        if "secret-key" in self.temp_values:
            env_key = getProviderSecretKeyEnvKey(self.provider)
            if env_key:
                os.environ[env_key] = self.temp_values["secret-key"]

        if "base-url" in self.temp_values:
            env_key = getProviderBaseUrlEnvKey(self.provider)
            if env_key:
                os.environ[env_key] = self.temp_values["base-url"]

        if "region" in self.temp_values:
            env_key = getProviderRegionEnvKey(self.provider)
            if env_key:
                os.environ[env_key] = self.temp_values["region"]

        if "langsmith" in self.temp_values and self.temp_values["langsmith"]:
            os.environ["LANGSMITH_API_KEY"] = self.temp_values["langsmith"]
            os.environ["LANGCHAIN_TRACING_V2"] = "true"

        os.environ[OPENWIKI_PROVIDER_ENV_KEY] = self.provider
        
        model_id = self.temp_values.get("model") or getDefaultModelId(self.provider)
        if model_id == "custom":
            model_id = "custom-model"
        os.environ["OPENWIKI_MODEL_ID"] = model_id

        # Generate config dict for onboarding.json
        onboarding_config = {
            "modeId": "code" if self.mode == "code" else "personal",
            "provider": self.provider,
            "modelId": model_id,
            "onboardingCompleted": True,
        }
        
        # Async persist config to onboarding.json
        import asyncio
        asyncio.run_coroutine_threadsafe(
            save_openwiki_onboarding_config(onboarding_config),
            asyncio.get_event_loop()
        )

        if self.on_complete:
            self.on_complete(onboarding_config)

        self.dismiss(onboarding_config)
