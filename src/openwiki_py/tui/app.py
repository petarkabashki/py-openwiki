import os
from typing import Any, Dict, Iterable, Optional, List
from textual.app import App, ComposeResult, SystemCommand
from textual.screen import Screen
from textual.widgets import Footer, Input
from textual.containers import Horizontal
from textual import work
from openwiki_py.tui.widgets import TuiHeader, ChatInput, PaneDivider
from openwiki_py.tui.chat import ChatHistory, ChatMessage
from openwiki_py.tui.run_log import RunLog
from openwiki_py.tui.slash import parse_slash_command, slash_command_options, SlashCommand
from openwiki_py.commands import RunCommand
from openwiki_py.constants import (
    getDefaultModelId,
    resolveConfiguredProvider,
    OPENWIKI_MODEL_ID_ENV_KEY,
    OPENWIKI_PROVIDER_ENV_KEY,
)
from openwiki_py.agent.types import OpenWikiRunEvent, OpenWikiCommand

class OpenWikiApp(App):
    CSS = """
    Screen {
        background: #0d0e15;
        color: #e1e1e6;
    }
    
    TuiHeader {
        background: #121214;
        color: #e1e1e6;
        height: 3;
        content-align: center middle;
        border-bottom: tall #202024;
    }
    
    Horizontal {
        height: 1fr;
    }
    
    ChatHistory {
        width: 60%;
        height: 100%;
        background: #0d0e15;
        padding: 1 2;
    }
    
    RunLog {
        width: 40%;
        height: 100%;
        background: #0f101a;
        border-left: solid #202024;
    }
    
    ChatInput {
        height: auto;
        border-top: tall #202024;
        background: #121214;
        padding: 1 2;
    }
    
    Input {
        background: #202024;
        color: #e1e1e6;
        border: solid #8257e5;
    }

    ChatMessage {
        background: #121214;
        border-left: solid #8257e5;
        padding: 1 2;
        margin: 1 0;
        height: auto;
    }

    ChatMessage.agent-message {
        background: #16161a;
        border-left: solid #a88df2;
    }
    
    ChatMessage.error-message {
        background: #1f1212;
        border-left: solid #ff5555;
    }
    
    SelectionMenu {
        background: #121214;
        border: solid #8257e5;
        padding: 1 2;
        margin: 1 2;
        height: auto;
        max-height: 15;
    }

    .menu-title {
        color: #a88df2;
        text-style: bold;
        margin-bottom: 1;
    }

    .menu-footer {
        color: #7c7c8a;
        margin-top: 1;
    }

    ListView#menu-list {
        background: #121214;
    }

    ListItem {
        padding: 0 1;
    }

    ListItem:focus {
        background: #8257e5;
        color: #ffffff;
    }
    """
    
    BINDINGS = [
        ("q", "quit", "Quit"),
        ("ctrl+c", "quit", "Quit"),
    ]
    
    def __init__(self, command: RunCommand, **kwargs) -> None:
        super().__init__(**kwargs)
        self.command = command
        self.provider = resolveConfiguredProvider()
        # Priority matches agent.runtime.resolve_model_id: explicit --modelId,
        # then the persisted OPENWIKI_MODEL_ID (loaded into os.environ from
        # ~/.openwiki/.env at startup), then the provider's built-in default.
        # The old `or "default"` fallback used a placeholder string that is
        # not a real model ID and also shadowed the persisted env var, since
        # it made the `options.modelId or os.environ.get(...)` check in
        # resolve_model_id always short-circuit to "default".
        self.model_id = (
            command.modelId
            or os.environ.get(OPENWIKI_MODEL_ID_ENV_KEY)
            or getDefaultModelId(self.provider)
        )
        self._prompt_state: Optional[Dict[str, Any]] = None
        self.current_agent_message: Optional[ChatMessage] = None
        
    def compose(self) -> ComposeResult:
        yield TuiHeader(model_id=self.model_id, subtitle="Interactive OpenWiki Session")
        with Horizontal():
            yield ChatHistory(id="chat-history")
            yield PaneDivider(left_id="chat-history", right_id="run-log", id="pane-divider")
            yield RunLog(id="run-log", highlight=True, markup=True, wrap=True, min_width=1)
        yield ChatInput()
        yield Footer()
        
    def on_mount(self) -> None:
        self.query_one(RunLog).write("Welcome to OpenWiki Interactive TUI! Type /help for commands.")
        
        from openwiki_py.credentials import needs_credential_setup
        if needs_credential_setup(mode=self.command.mode):
            from openwiki_py.tui.onboarding.screens import OnboardingScreen
            self.push_screen(
                OnboardingScreen(
                    mode=self.command.mode,
                    on_complete=self.handle_onboarding_complete
                )
            )

    def handle_onboarding_complete(self, config: Dict[str, Any]) -> None:
        self.provider = config.get("provider", self.provider)
        self.model_id = config.get("modelId", self.model_id)
        self.query_one(TuiHeader).update_status("Onboarding setup saved", model_id=self.model_id)
        
        if self.command.mode == "personal":
            from openwiki_py.tui.onboarding.ingestion import IngestionScreen
            self.push_screen(
                IngestionScreen(
                    on_complete=self.handle_ingestion_complete
                )
            )
        else:
            self.query_one(RunLog).write(
                f"[bold #4caf50]Onboarding setup complete![/] provider=[bold]{self.provider}[/], model=[bold]{self.model_id}[/]."
            )

    def handle_ingestion_complete(self, source_instances: List[Dict[str, Any]]) -> None:
        log = self.query_one(RunLog)
        log.write("[bold #4caf50]Ingestion setup completed![/]")
        for instance in source_instances:
            log.write(f"  - Enabled connector: [bold]{instance['name']}[/]")

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id != "chat-input":
            # Not the main chat box (e.g. a masked credential input on a
            # pushed onboarding/ingestion/oauth screen) -- those screens stop
            # this event themselves, but never treat a stray one as a chat
            # message, since that would leak secrets into the transcript and
            # forward them to the agent.
            return

        text = event.value.strip()
        if not text:
            return

        input_widget = self.query_one("#chat-input", Input)
        input_widget.value = ""

        self.handle_user_input(text)

    def handle_user_input(self, text: str) -> None:
        if self._prompt_state:
            prompt_type = self._prompt_state["type"]
            self.save_prompted_value(prompt_type, text)
            return

        slash = parse_slash_command(text)
        if slash:
            self.execute_slash_command(slash)
        else:
            history = self.query_one(ChatHistory)
            history.mount(ChatMessage(sender="user", text=text))
            history.scroll_end()
            
            self.current_agent_message = None
            self.run_agent_task(text)

    @work
    async def run_agent_task(self, message: str) -> None:
        from openwiki_py.agent.types import OpenWikiRunOptions
        from openwiki_py.tui.workers import run_agent_in_worker
        from openwiki_py.agent.runtime import create_openwiki_thread_id
        
        cwd = os.getcwd()
        options = OpenWikiRunOptions(
            debug=True,
            isFollowup=True,
            modelId=self.model_id,
            outputMode="repository" if self.command.mode == "code" else "local-wiki",
            threadId=create_openwiki_thread_id(cwd),
            userMessage=message,
            onEvent=self.handle_stream_event,
        )
        
        self.query_one(TuiHeader).update_status("Agent running...", model_id=self.model_id)
        
        try:
            await run_agent_in_worker("chat", cwd, options)
            self.query_one(TuiHeader).update_status("Ready for chat", model_id=self.model_id)
        except Exception as e:
            self.query_one(TuiHeader).update_status("Run failed", model_id=self.model_id)
            self.query_one(RunLog).log_debug(f"Error running agent: {str(e)}")
            
            history = self.query_one(ChatHistory)
            history.mount(ChatMessage(sender="error", text=str(e)))
            history.scroll_end()

    @work
    async def run_doc_task(self, command_name: OpenWikiCommand) -> None:
        from openwiki_py.agent.types import OpenWikiRunOptions
        from openwiki_py.tui.workers import run_agent_in_worker
        from openwiki_py.agent.runtime import create_openwiki_thread_id
        
        cwd = os.getcwd()
        options = OpenWikiRunOptions(
            debug=True,
            isFollowup=False,
            modelId=self.model_id,
            outputMode="repository" if self.command.mode == "code" else "local-wiki",
            threadId=create_openwiki_thread_id(cwd),
            userMessage=None,
            onEvent=self.handle_stream_event,
        )
        
        self.query_one(TuiHeader).update_status(f"Running {command_name}...", model_id=self.model_id)
        
        try:
            await run_agent_in_worker(command_name, cwd, options)
            self.query_one(TuiHeader).update_status("Ready for chat", model_id=self.model_id)
            self.query_one(RunLog).log_info(f"OpenWiki {command_name} pass completed successfully!")
        except Exception as e:
            self.query_one(TuiHeader).update_status("Run failed", model_id=self.model_id)
            self.query_one(RunLog).log_debug(f"Error running {command_name}: {str(e)}")

    def handle_stream_event(self, event: OpenWikiRunEvent) -> None:
        # Called synchronously from the same asyncio task/thread as the app
        # (run_agent_task/run_doc_task are async @work jobs, not thread=True
        # workers), so UI methods are invoked directly rather than marshaled
        # across threads with call_from_thread.
        if event.type == "text":
            # Direct text tokens
            if getattr(event, "source", "main") in ("main", "subgraph"):
                self.append_agent_text(event.text)
        elif event.type == "tool_start":
            tool_name = getattr(event, "name", "unknown")
            tool_input = str(getattr(event, "input", ""))
            self.query_one(RunLog).log_tool_start(tool_name, tool_input)
        elif event.type == "tool_end":
            tool_name = getattr(event, "name", "unknown")
            tool_status = str(getattr(event, "status", ""))
            self.query_one(RunLog).log_tool_end(tool_name, tool_status)
        elif event.type == "debug":
            msg = getattr(event, "message", "")
            self.query_one(RunLog).log_debug(msg)

    def append_agent_text(self, text: str) -> None:
        history = self.query_one(ChatHistory)
        if not self.current_agent_message:
            self.current_agent_message = ChatMessage(sender="agent", text=text)
            history.mount(self.current_agent_message)
        else:
            self.current_agent_message.update_text(text)
        history.scroll_end()

    def get_system_commands(self, screen: Screen) -> Iterable[SystemCommand]:
        yield from super().get_system_commands(screen)
        for opt in slash_command_options:
            yield SystemCommand(
                opt.label,
                opt.description,
                lambda command=opt.label: self.execute_slash_command(
                    SlashCommand(command=command, args=[])
                ),
            )

    def execute_slash_command(self, slash: SlashCommand) -> None:
        log = self.query_one(RunLog)
        cmd = slash.command

        if cmd == "/exit":
            self.exit(0)
            
        elif cmd == "/clear":
            history = self.query_one(ChatHistory)
            # Clear all ChatMessage children
            for child in list(history.children):
                child.remove()
            log.clear()
            log.write("Chat history cleared. Started fresh thread.")
            
        elif cmd == "/help":
            log.write("[bold #8257e5]Available Slash Commands:[/]")
            for opt in slash_command_options:
                log.write(f"  [bold]{opt.label}[/] - {opt.description}")
                
        elif cmd == "/provider":
            self.show_provider_menu()
            
        elif cmd == "/model":
            if slash.args:
                new_model = slash.args[0]
                self.model_id = new_model
                self.query_one(TuiHeader).update_status("Model updated", model_id=new_model)
                log.write(f"Model switched to: [bold]{new_model}[/]")
                self.persist_env_updates({OPENWIKI_MODEL_ID_ENV_KEY: new_model})
            else:
                self.show_model_menu()
                
        elif cmd == "/api-key":
            if slash.args:
                new_key = slash.args[0]
                self.save_api_key(new_key)
            else:
                self.prompt_for_value("api-key", "Enter API key for the current provider: ")
                
        elif cmd == "/langsmith-key":
            if slash.args:
                new_key = slash.args[0]
                self.save_langsmith_key(new_key)
            else:
                self.prompt_for_value("langsmith-key", "Enter LangSmith API key (leave empty to clear): ")
                
        elif cmd in ("/init", "/update"):
            from typing import cast
            self.run_doc_task(cast(OpenWikiCommand, cmd[1:]))
            
        else:
            log.write(f"[bold #ff5555]Unknown command:[/] {cmd}. Type /help for assistance.")

    def show_provider_menu(self) -> None:
        from openwiki_py.constants import SELECTABLE_OPENWIKI_PROVIDERS, getProviderLabel, OpenWikiProvider
        from openwiki_py.tui.menus import SelectionMenu
        from typing import cast
        
        options = []
        for provider in SELECTABLE_OPENWIKI_PROVIDERS:
            p_cast = cast(OpenWikiProvider, provider)
            options.append({
                "id": provider,
                "label": getProviderLabel(p_cast),
                "description": f"default: {getDefaultModelId(p_cast)}"
            })
            
        menu = SelectionMenu(
            title="Select Model Provider",
            options=options,
            on_select=self.handle_provider_select,
        )
        self.mount(menu, before=self.query_one(ChatInput))

    def show_model_menu(self) -> None:
        from openwiki_py.constants import getProviderModelOptions
        from openwiki_py.tui.menus import SelectionMenu
        
        model_options = getProviderModelOptions(self.provider)
        
        options = []
        for model in model_options:
            options.append({
                "id": model.id,
                "label": model.label,
                "description": model.id
            })
            
        if not options:
            self.query_one(RunLog).write("[bold #ff9f1c]No default models configured for this provider. Use '/model <model-id>' to set a custom model ID.[/]")
            return
            
        menu = SelectionMenu(
            title=f"Select Model for {self.provider}",
            options=options,
            on_select=self.handle_model_select,
        )
        self.mount(menu, before=self.query_one(ChatInput))

    def handle_provider_select(self, provider_id: str) -> None:
        self.provider = provider_id  # type: ignore
        self.model_id = getDefaultModelId(self.provider)
        self.query_one(TuiHeader).update_status(f"Provider switched to {self.provider}", model_id=self.model_id)
        self.query_one(RunLog).write(f"Provider switched to [bold]{self.provider}[/], model set to [bold]{self.model_id}[/].")
        self.persist_env_updates({
            OPENWIKI_PROVIDER_ENV_KEY: provider_id,
            OPENWIKI_MODEL_ID_ENV_KEY: self.model_id,
        })

    def handle_model_select(self, model_id: str) -> None:
        self.model_id = model_id
        self.query_one(TuiHeader).update_status("Model updated", model_id=model_id)
        self.query_one(RunLog).write(f"Model switched to: [bold]{model_id}[/]")
        self.persist_env_updates({OPENWIKI_MODEL_ID_ENV_KEY: model_id})

    def persist_env_updates(self, updates: Dict[str, str]) -> None:
        """Write env var updates to ~/.openwiki/.env (not just os.environ),
        so settings changed mid-session (model, API key, LangSmith key)
        survive a restart the same way onboarding-set values do."""
        from openwiki_py.env import save_openwiki_env_sync
        try:
            save_openwiki_env_sync(updates)
        except OSError as e:
            try:
                self.query_one(RunLog).log_debug(f"Failed to persist env updates: {e}")
            except Exception:
                pass

    def prompt_for_value(self, prompt_type: str, prompt_message: str) -> None:
        self._prompt_state = {"type": prompt_type}
        log = self.query_one(RunLog)
        log.write(f"[bold #a88df2]{prompt_message}[/]")
        input_widget = self.query_one("#chat-input", Input)
        input_widget.placeholder = prompt_message
        input_widget.password = (prompt_type == "api-key" or prompt_type == "langsmith-key")

    def save_prompted_value(self, prompt_type: str, value: str) -> None:
        input_widget = self.query_one("#chat-input", Input)
        self._prompt_state = None
        input_widget.placeholder = "Type a message or slash command..."
        input_widget.password = False
        
        if prompt_type == "api-key":
            self.save_api_key(value)
        elif prompt_type == "langsmith-key":
            self.save_langsmith_key(value)

    def save_api_key(self, key: str) -> None:
        log = self.query_one(RunLog)
        if not key:
            log.write("[bold #ff5555]API key cannot be empty.[/]")
            return
        from openwiki_py.constants import getProviderApiKeyEnvKey
        env_key = getProviderApiKeyEnvKey(self.provider)
        if env_key:
            os.environ[env_key] = key
            self.persist_env_updates({env_key: key})
            log.write(f"API key for [bold]{self.provider}[/] saved.")
        else:
            log.write(f"Provider [bold]{self.provider}[/] does not require an API key.")

    def save_langsmith_key(self, key: str) -> None:
        log = self.query_one(RunLog)
        if key:
            os.environ["LANGSMITH_API_KEY"] = key
            os.environ["LANGCHAIN_TRACING_V2"] = "true"
            self.persist_env_updates({"LANGSMITH_API_KEY": key, "LANGCHAIN_TRACING_V2": "true"})
            log.write("LangSmith tracking key saved.")
        else:
            os.environ.pop("LANGSMITH_API_KEY", None)
            os.environ.pop("LANGCHAIN_TRACING_V2", None)
            self.persist_env_updates({"LANGSMITH_API_KEY": "", "LANGCHAIN_TRACING_V2": ""})
            log.write("LangSmith key cleared.")
