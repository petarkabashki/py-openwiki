from textual.widgets import RichLog

class RunLog(RichLog):
    """A log panel that shows tool invocations and agent debug events in real-time."""
    
    def log_tool_start(self, tool_name: str, args: str) -> None:
        self.write(f"[bold #ff9f1c]🔧 Running tool:[/] [bold]{tool_name}[/]({args})")
        
    def log_tool_end(self, tool_name: str, result: str) -> None:
        self.write(f"[bold #4caf50]✅ Completed tool:[/] [bold]{tool_name}[/] -> {result}")
        
    def log_debug(self, message: str) -> None:
        self.write(f"[bold #7c7c8a]🐛 Debug:[/] {message}")

    def log_info(self, message: str) -> None:
        self.write(f"[bold #00bcd4]ℹ️ Info:[/] {message}")
