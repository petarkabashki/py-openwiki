from typing import List, NamedTuple, Optional

class SlashCommand(NamedTuple):
    command: str
    args: List[str]

class SlashCommandOption(NamedTuple):
    id: str
    label: str
    description: str

slash_command_options = [
    SlashCommandOption("provider", "/provider", "Switch the model provider"),
    SlashCommandOption("model", "/model", "Switch the current provider model"),
    SlashCommandOption("api-key", "/api-key", "Set the API key for the current provider"),
    SlashCommandOption("langsmith-key", "/langsmith-key", "Set or clear the LangSmith API key"),
    SlashCommandOption("init", "/init", "Run an initial OpenWiki documentation pass"),
    SlashCommandOption("update", "/update", "Update existing OpenWiki documentation"),
    SlashCommandOption("clear", "/clear", "Start a fresh thread and clear chat history"),
    SlashCommandOption("help", "/help", "Show slash command help"),
    SlashCommandOption("exit", "/exit", "Exit OpenWiki"),
]

def parse_slash_command(text: str) -> Optional[SlashCommand]:
    trimmed = text.strip()
    if not trimmed.startswith("/"):
        return None
    parts = trimmed.split()
    if not parts:
        return None
    return SlashCommand(command=parts[0].lower(), args=parts[1:])
