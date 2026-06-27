"""Unit tests for the tool-use response normalisation (Block 3b).

The real ``AnthropicLLMClient.complete_with_tools`` calls the SDK and is exercised
by a key-gated integration test, not here. What is unit-tested is the pure
normalisation: turning an SDK response's ``content`` blocks into the typed
``LLMToolResult`` the react loop consumes — text concatenation and tool_use
extraction, independent of the network.
"""
from __future__ import annotations

from types import SimpleNamespace
from typing import Any

from chatbot.models.client import (
    ToolUseBlock,
    _extract_text,
    _extract_tool_uses,
)


def _text_block(text: str) -> Any:
    return SimpleNamespace(type="text", text=text)


def _tool_use_block(*, block_id: str, name: str, tool_input: dict[str, Any]) -> Any:
    return SimpleNamespace(
        type="tool_use", id=block_id, name=name, input=tool_input
    )


def test_extract_text_concatenates_only_text_blocks() -> None:
    content = [
        _text_block("Hello "),
        _tool_use_block(block_id="t1", name="search", tool_input={"q": "x"}),
        _text_block("world"),
    ]
    assert _extract_text(content) == "Hello world"


def test_extract_text_is_empty_when_no_text_blocks() -> None:
    content = [_tool_use_block(block_id="t1", name="search", tool_input={})]
    assert _extract_text(content) == ""


def test_extract_tool_uses_returns_typed_blocks_in_order() -> None:
    content = [
        _tool_use_block(block_id="t1", name="search", tool_input={"q": "x"}),
        _text_block("thinking"),
        _tool_use_block(block_id="t2", name="read", tool_input={"id": 7}),
    ]
    assert _extract_tool_uses(content) == (
        ToolUseBlock(id="t1", name="search", input={"q": "x"}),
        ToolUseBlock(id="t2", name="read", input={"id": 7}),
    )


def test_extract_tool_uses_is_empty_when_no_tool_use_blocks() -> None:
    content = [_text_block("just an answer")]
    assert _extract_tool_uses(content) == ()


def test_extract_tool_uses_copies_input_so_the_block_is_independent() -> None:
    original = {"q": "x"}
    content = [_tool_use_block(block_id="t1", name="search", tool_input=original)]

    (block,) = _extract_tool_uses(content)
    original["q"] = "mutated"

    # the extracted block holds its own copy, not the SDK object's dict
    assert block.input == {"q": "x"}


def test_extract_tool_uses_deep_copies_nested_input_structures() -> None:
    # Real tool schemas nest dicts/lists; the copy must isolate those too.
    original = {"filters": {"date_range": {"from": "2026-01-01"}}}
    content = [_tool_use_block(block_id="t1", name="search", tool_input=original)]

    (block,) = _extract_tool_uses(content)
    original["filters"]["date_range"]["from"] = "mutated"

    assert block.input == {"filters": {"date_range": {"from": "2026-01-01"}}}
