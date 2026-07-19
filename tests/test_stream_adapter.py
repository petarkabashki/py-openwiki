from langchain_core.messages import AIMessageChunk
from openwiki_py.agent.stream_adapter import parse_stream_event
from openwiki_py.agent.types import TextEvent, ToolStartEvent, ToolEndEvent, DebugEvent

def test_parses_chat_model_stream_text_from_main_and_subgraph():
    # Main model stream event
    event_main = {
        "event": "on_chat_model_stream",
        "name": "ChatOpenAI",
        "run_id": "run-1",
        "parent_ids": ["parent-1"], # len <= 1 (if parent-1 is the only parent, e.g. main agent)
        "metadata": {},
        "data": {
            "chunk": AIMessageChunk(content="Hello")
        }
    }
    parsed_main = parse_stream_event(event_main)
    assert isinstance(parsed_main, TextEvent)
    assert parsed_main.text == "Hello"
    assert parsed_main.source == "main"

    # Subgraph model stream event (identified by len(parent_ids) > 1)
    event_sub = {
        "event": "on_chat_model_stream",
        "name": "ChatOpenAI",
        "run_id": "run-2",
        "parent_ids": ["parent-1", "parent-2"],
        "metadata": {},
        "data": {
            "chunk": AIMessageChunk(content=" world")
        }
    }
    parsed_sub = parse_stream_event(event_sub)
    assert isinstance(parsed_sub, TextEvent)
    assert parsed_sub.text == " world"
    assert parsed_sub.source == "subgraph"

    # Subgraph identified by langgraph_checkpoint_ns
    event_sub_ns = {
        "event": "on_chat_model_stream",
        "name": "ChatOpenAI",
        "run_id": "run-3",
        "parent_ids": ["parent-1"],
        "metadata": {
            "langgraph_checkpoint_ns": "subagent:researcher"
        },
        "data": {
            "chunk": AIMessageChunk(content="!")
        }
    }
    parsed_sub_ns = parse_stream_event(event_sub_ns)
    assert isinstance(parsed_sub_ns, TextEvent)
    assert parsed_sub_ns.text == "!"
    assert parsed_sub_ns.source == "subgraph"

def test_parses_tool_start_events_with_formatted_args():
    event_tool = {
        "event": "on_tool_start",
        "name": "write_file",
        "run_id": "tool-run-1",
        "parent_ids": ["run-1"],
        "metadata": {},
        "data": {
            "input": {
                "file_path": "/openwiki/quickstart.md",
                "content": "some text"
            }
        }
    }
    parsed_tool = parse_stream_event(event_tool)
    assert isinstance(parsed_tool, ToolStartEvent)
    assert parsed_tool.id == "tool-run-1"
    assert parsed_tool.name == "write_file"
    assert parsed_tool.input == {
        "file_path": "/openwiki/quickstart.md",
        "content": "some text"
    }
    assert 'write_file(file_path="/openwiki/quickstart.md", content="some text")' in parsed_tool.call

def test_parses_tool_end_and_error_events():
    event_end = {
        "event": "on_tool_end",
        "name": "write_file",
        "run_id": "tool-run-1",
        "parent_ids": ["run-1"],
        "metadata": {},
        "data": {
            "output": "Successfully wrote file."
        }
    }
    parsed_end = parse_stream_event(event_end)
    assert isinstance(parsed_end, ToolEndEvent)
    assert parsed_end.id == "tool-run-1"
    assert parsed_end.status == "finished"

    event_error = {
        "event": "on_tool_error",
        "name": "write_file",
        "run_id": "tool-run-2",
        "parent_ids": ["run-1"],
        "metadata": {},
        "data": {
            "error": "Access denied"
        }
    }
    parsed_error = parse_stream_event(event_error)
    assert isinstance(parsed_error, ToolEndEvent)
    assert parsed_error.id == "tool-run-2"
    assert parsed_error.status == "error"

def test_emits_debug_event_for_unhandled_events_in_debug_mode():
    event_unhandled = {
        "event": "on_chain_start",
        "name": "RunnableLambda",
        "run_id": "chain-run-1",
        "parent_ids": [],
        "metadata": {},
        "data": {}
    }
    parsed_normal = parse_stream_event(event_unhandled, debug=False)
    assert parsed_normal is None

    parsed_debug = parse_stream_event(event_unhandled, debug=True)
    assert isinstance(parsed_debug, DebugEvent)
    assert "stream.unhandledChunk" in parsed_debug.message
