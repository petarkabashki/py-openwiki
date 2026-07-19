from textual.widgets import Static
from textual.containers import VerticalScroll
from rich.text import Text

class ChatMessage(Static):
    """A beautiful message bubble for chat history."""
    
    def __init__(self, sender: str, text: str, **kwargs) -> None:
        super().__init__(**kwargs)
        self.sender = sender
        self.text_content = text
        if sender == "user":
            self.add_class("user-message")
        elif sender == "error":
            self.add_class("error-message")
        else:
            self.add_class("agent-message")

    def render(self) -> Text:
        render_text = Text()
        if self.sender == "user":
            render_text.append("You\n", style="bold #8257e5")
            render_text.append(self.text_content, style="#e1e1e6")
        elif self.sender == "error":
            render_text.append("⚠️ OpenWiki Run Error\n", style="bold #ff5555")
            render_text.append(self.text_content, style="#ff9999")
        else:
            render_text.append("OpenWiki\n", style="bold #a88df2")
            render_text.append(self.text_content, style="#e1e1e6")
        return render_text

    def update_text(self, next_text: str) -> None:
        self.text_content += next_text
        self.update(self.render())

class ChatHistory(VerticalScroll):
    """Scrollable container for all chat messages."""
    pass
