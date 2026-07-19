import json
from typing import Any, AsyncIterator, Dict, Optional
from openwiki_py.agent.types import (
    OpenWikiRunEvent,
    TextEvent,
    ToolStartEvent,
    ToolEndEvent,
    DebugEvent,
)

def format_tool_call_name(name: str) -> str:
    return "Execute" if name == "execute" else name

def format_tool_value(value: Any) -> str:
    if isinstance(value, str):
        return json.dumps(value)
    try:
        return json.dumps(value)
    except Exception:
        return str(value)

def format_tool_args(input_val: Any) -> str:
    if isinstance(input_val, str):
        try:
            input_val = json.loads(input_val)
        except Exception:
            pass

    if isinstance(input_val, dict):
        parts = []
        for key, val in input_val.items():
            parts.append(f"{key}={format_tool_value(val)}")
        return ", ".join(parts)

    if isinstance(input_val, list):
        return ", ".join(format_tool_value(val) for val in input_val)

    if input_val is None:
        return ""

    return format_tool_value(input_val)

def is_subgraph_event(event: Dict[str, Any]) -> bool:
    metadata = event.get("metadata", {})
    checkpoint_ns = metadata.get("langgraph_checkpoint_ns", "")
    parent_ids = event.get("parent_ids", [])
    return bool(checkpoint_ns) or len(parent_ids) > 1

async def iter_openwiki_events(
    agent: Any,
    input_val: Any,
    *,
    thread_id: str,
    debug: bool = False,
) -> AsyncIterator[OpenWikiRunEvent]:
    config = {"configurable": {"thread_id": thread_id}}
    
    # We use astream_events version "v2"
    async for event in agent.astream_events(input_val, config=config, version="v2"):
        normalized = parse_stream_event(event, debug=debug)
        if normalized is not None:
            yield normalized

def parse_stream_event(event: Dict[str, Any], debug: bool = False) -> Optional[OpenWikiRunEvent]:
    event_type = event.get("event")
    event.get("metadata", {})
    event.get("parent_ids", [])
    run_id = event.get("run_id", "")
    name = event.get("name", "")
    data = event.get("data", {})

    is_subgraph = is_subgraph_event(event)

    # 1. Chat model streaming text
    if event_type == "on_chat_model_stream":
        chunk = data.get("chunk")
        text = ""
        if chunk:
            content = getattr(chunk, "content", None) or chunk
            if isinstance(content, str):
                text = content
            elif isinstance(content, list):
                for block in content:
                    if isinstance(block, dict):
                        text += block.get("text", "")
                    elif isinstance(block, str):
                        text += block
                    elif hasattr(block, "text"):
                        text += getattr(block, "text", "")

        if text:
            return TextEvent(
                text=text,
                source="subgraph" if is_subgraph else "main",
            )

    # 2. Tool start
    elif event_type == "on_tool_start":
        input_val = data.get("input")
        call = f"{format_tool_call_name(name)}({format_tool_args(input_val)})"
        return ToolStartEvent(
            id=run_id,
            name=name,
            call=call,
            input=input_val,
        )

    # 3. Tool end / error
    elif event_type in ("on_tool_end", "on_tool_error"):
        return ToolEndEvent(
            id=run_id,
            name=name,
            status="error" if event_type == "on_tool_error" else "finished",
        )

    # unhandled events in debug mode
    if debug:
        # Emit a debug event sample of unhandled event shapes
        return DebugEvent(
            message=f"stream.unhandledChunk event={event_type} name={name} run_id={run_id}"
        )

    return None
