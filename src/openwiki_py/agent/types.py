from typing import Any, Callable, Literal, Optional, Union
from dataclasses import dataclass

OpenWikiCommand = Literal["chat", "init", "update"]
OpenWikiOutputMode = Literal["local-wiki", "repository"]

@dataclass
class OpenWikiRunResult:
    command: OpenWikiCommand
    model: str
    skipped: Optional[bool] = None

@dataclass
class TextEvent:
    text: str
    type: Literal["text"] = "text"
    source: Optional[Literal["main", "subgraph"]] = None

@dataclass
class ToolStartEvent:
    call: str
    id: str
    input: Any
    name: str
    type: Literal["tool_start"] = "tool_start"

@dataclass
class ToolEndEvent:
    id: str
    name: str
    status: Literal["error", "finished"]
    type: Literal["tool_end"] = "tool_end"

@dataclass
class DebugEvent:
    message: str
    type: Literal["debug"] = "debug"

OpenWikiRunEvent = Union[TextEvent, ToolStartEvent, ToolEndEvent, DebugEvent]

@dataclass
class OpenWikiRunOptions:
    debug: Optional[bool] = None
    isFollowup: Optional[bool] = None
    modelId: Optional[str] = None
    onEvent: Optional[Callable[[OpenWikiRunEvent], None]] = None
    outputMode: Optional[OpenWikiOutputMode] = None
    threadId: Optional[str] = None
    userMessage: Optional[str] = None
    telemetryFile: Optional[str] = None

@dataclass
class UpdateMetadata:
    updatedAt: str
    command: OpenWikiCommand
    model: str
    gitHead: Optional[str] = None

@dataclass
class RunContext:
    lastUpdate: Optional[UpdateMetadata]
    gitSummary: str
    wikiGoal: Optional[str] = None
