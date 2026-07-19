import os
import uuid
import webbrowser
from typing import Any, Optional, Callable
from textual.screen import Screen
from textual.widgets import Label, Button, Footer
from textual.containers import Vertical, Horizontal
from textual.app import ComposeResult
from textual import work
from openwiki_py.auth.oauth import run_oauth_callback_server, get_oauth_authorization_url

class OAuthLoginScreen(Screen):
    CSS = """
    OAuthLoginScreen {
        background: #0d0e15;
        align: center middle;
    }
    
    Vertical#oauth-panel {
        width: 75;
        height: auto;
        border: double #8257e5;
        background: #121214;
        padding: 2 4;
    }
    
    .oauth-title {
        color: #a88df2;
        text-style: bold;
        margin-bottom: 1;
        content-align: center middle;
    }
    
    .oauth-info {
        margin-bottom: 2;
        color: #e1e1e6;
        content-align: center middle;
    }
    
    .oauth-status {
        margin-bottom: 2;
        color: #ff9f1c;
        text-style: italic;
        content-align: center middle;
    }
    
    Horizontal#oauth-buttons {
        height: auto;
        align: center middle;
        margin-top: 1;
    }
    
    Button {
        margin: 0 1;
    }
    """

    def __init__(self, provider_id: str = "openai", on_complete: Optional[Callable[[str], None]] = None, **kwargs) -> None:
        super().__init__(**kwargs)
        self.provider_id = provider_id
        self.on_complete = on_complete
        self.state_token = str(uuid.uuid4())
        self.port = 3000
        self.redirect_uri = f"http://127.0.0.1:{self.port}/callback"
        self.auth_url = get_oauth_authorization_url(self.provider_id, self.redirect_uri, self.state_token)

    def compose(self) -> ComposeResult:
        with Vertical(id="oauth-panel"):
            yield Label(f"OAUTH AUTHENTICATION: {self.provider_id.upper()}", id="oauth-title", classes="oauth-title")
            yield Label(
                f"We need to authorize OpenWiki with {self.provider_id.title()}.\n"
                "Click 'Open Browser' to log in via your web browser.",
                id="oauth-info",
                classes="oauth-info"
            )
            yield Label("Status: Waiting for user action...", id="oauth-status", classes="oauth-status")
            with Horizontal(id="oauth-buttons"):
                yield Button("Cancel", id="btn-oauth-cancel", variant="default")
                yield Button("Open Browser", id="btn-oauth-open", variant="primary")
        yield Footer()

    def on_mount(self) -> None:
        # Launch callback server on a background worker thread
        self.run_background_server()

    @work(thread=True)
    def run_background_server(self) -> None:
        self.app.call_from_thread(self.update_status, "Status: Listening on port 3000 for redirect callback...")
        try:
            result = run_oauth_callback_server(self.port)
            # Verify state token matches
            state, code = result.split(":", 1)
            if state != self.state_token:
                raise Exception("OAuth state token mismatch (possible CSRF attempt).")
            
            # OAuth success
            self.app.call_from_thread(self.handle_success, code)
        except Exception as e:
            self.app.call_from_thread(self.handle_failure, str(e))

    def update_status(self, text: str) -> None:
        self.query_one("#oauth-status", Label).update(text)

    def handle_success(self, code: str) -> None:
        self.update_status("Status: Authorization successful! Closing setup...")
        # Save token to env/session or callback
        os.environ[f"OPENWIKI_{self.provider_id.upper()}_OAUTH_CODE"] = code
        if self.on_complete:
            self.on_complete(code)
        self.dismiss(code)

    def handle_failure(self, error_msg: str) -> None:
        self.update_status(f"Status: Authorization failed. {error_msg}")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-oauth-cancel":
            self.dismiss(None)
        elif event.button.id == "btn-oauth-open":
            webbrowser.open(self.auth_url)
            self.update_status("Status: Opening browser. Complete login there...")
DefinitionType = Any
