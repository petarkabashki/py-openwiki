from textual import events
from textual.widgets import Input, Static
from textual.containers import Vertical
from textual.suggester import Suggester
from rich.text import Text
from typing import Optional

from openwiki_py.tui.slash import slash_command_options

class OpenWikiCommandSuggester(Suggester):
    def __init__(self, app) -> None:
        super().__init__(case_sensitive=False)
        self.app = app

    async def get_suggestion(self, value: str) -> Optional[str]:
        if not value:
            return None

        # Check for /provider command parameters
        if value.startswith("/provider ") or value == "/provider":
            from openwiki_py.constants import SELECTABLE_OPENWIKI_PROVIDERS
            prefix = value[10:] if value.startswith("/provider ") else ""
            for p in SELECTABLE_OPENWIKI_PROVIDERS:
                if p.lower().startswith(prefix.lower()):
                    return f"/provider {p}"
            return None

        # Check for /model command parameters
        if value.startswith("/model ") or value == "/model":
            from openwiki_py.constants import getProviderModelOptions
            prefix = value[7:] if value.startswith("/model ") else ""
            model_options = getProviderModelOptions(self.app.provider)
            for model in model_options:
                if model.id.lower().startswith(prefix.lower()):
                    return f"/model {model.id}"
            return None

        # Fallback to standard commands
        for opt in slash_command_options:
            if opt.label.lower().startswith(value.lower()):
                return opt.label
                
        return None

class TuiHeader(Static):
    """A beautiful custom header for OpenWiki TUI."""
    
    def __init__(self, model_id: Optional[str] = None, subtitle: str = "Ready for chat", **kwargs) -> None:
        super().__init__(**kwargs)
        self.model_id = model_id
        self.subtitle = subtitle

    def update_status(self, subtitle: str, model_id: Optional[str] = None) -> None:
        self.subtitle = subtitle
        if model_id is not None:
            self.model_id = model_id
        self.update(self.render())

    def render(self) -> Text:
        header_text = Text()
        header_text.append("◆ OpenWiki ", style="bold #8257e5")
        
        if self.model_id:
            header_text.append(f"({self.model_id}) ", style="bold #a88df2")
            
        header_text.append(f"| {self.subtitle}", style="#e1e1e6")
        return header_text

class ChatInput(Vertical):
    """Container for input field and controls."""

    def compose(self):
        yield Input(
            placeholder="Type a message or slash command...",
            id="chat-input"
        )

    def on_mount(self) -> None:
        self.query_one("#chat-input", Input).suggester = OpenWikiCommandSuggester(self.app)

class PaneDivider(Static, can_focus=True):
    """A vertical divider that resizes the sibling panes on either side of it.

    Keyboard (left/right arrow keys, once focused) is the reliable way to
    resize: real terminals vary widely in whether/how they report continuous
    mouse-move during a drag, so click-drag is offered as a bonus but isn't
    the only way to do this. Both paths funnel through `_apply_fraction` so
    they always agree on the current split.
    """

    ALLOW_SELECT = False

    DEFAULT_CSS = """
    PaneDivider {
        width: 1;
        height: 100%;
        background: #202024;
        color: #7c7c8a;
        content-align: center middle;
    }

    PaneDivider:hover {
        background: #8257e5;
        color: #ffffff;
    }

    PaneDivider:focus {
        background: #a88df2;
        color: #ffffff;
    }
    """

    BINDINGS = [
        ("left", "nudge(-1)", "Shrink left pane"),
        ("right", "nudge(1)", "Grow left pane"),
    ]

    def __init__(
        self,
        left_id: str,
        right_id: str,
        fraction: float = 0.6,
        step: float = 0.02,
        min_fraction: float = 0.15,
        max_fraction: float = 0.85,
        **kwargs,
    ) -> None:
        super().__init__("⋮", **kwargs)
        self.left_id = left_id
        self.right_id = right_id
        self.fraction = fraction
        self.step = step
        self.min_fraction = min_fraction
        self.max_fraction = max_fraction
        self._dragging = False

    def on_mount(self) -> None:
        self._apply_fraction(self.fraction)

    def _apply_fraction(self, fraction: float) -> None:
        if self.parent is None:
            return
        self.fraction = max(self.min_fraction, min(self.max_fraction, fraction))
        left = self.parent.query_one(f"#{self.left_id}")
        right = self.parent.query_one(f"#{self.right_id}")
        left.styles.width = f"{self.fraction * 100:.1f}%"
        right.styles.width = f"{(1 - self.fraction) * 100:.1f}%"

    def action_nudge(self, direction: int) -> None:
        self._apply_fraction(self.fraction + direction * self.step)

    def on_mouse_down(self, event: events.MouseDown) -> None:
        self.focus()
        self._dragging = True
        self.capture_mouse()
        event.stop()

    def on_mouse_up(self, event: events.MouseUp) -> None:
        if self._dragging:
            self._dragging = False
            self.release_mouse()
            event.stop()

    def on_mouse_move(self, event: events.MouseMove) -> None:
        if not self._dragging or self.parent is None:
            return

        container_width = self.parent.size.width
        if container_width <= 0:
            return

        local_x = event.screen_x - self.parent.region.x
        self._apply_fraction(local_x / container_width)
        event.stop()
