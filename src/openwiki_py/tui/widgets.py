from textual.widgets import Input, Static
from textual.containers import Vertical
from rich.text import Text
from typing import Optional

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
        yield Input(placeholder="Type a message or slash command...", id="chat-input")
