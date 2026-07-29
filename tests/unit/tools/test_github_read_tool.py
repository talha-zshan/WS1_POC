"""Unit tests for GitHubReadTool (block 4b; MCP client now the ``mcp`` SDK).

A READ ExternalDataTool over WS1's MCP client (Decision K.1). It wraps the
github-mcp-server's ``get_file_contents`` so the deep agent can read a repo while
the loop records a read-only ExternalDataAccess. The client is the SDK-backed
``McpClient``; tests inject a ``FakeMcpClient`` (the narrow ``call_tool`` surface)
so no subprocess or network is involved.
"""
from __future__ import annotations

from typing import Any

from chatbot.tools.github_read_tool import MAX_CONTENT_CHARS, GitHubReadTool
from chatbot.tools.interface import AccessMode, ExternalDataTool
from tests.helpers import FakeMcpClient

# The real github-mcp-server answers a FILE read with TWO blocks: a text block
# carrying only metadata, and an embedded RESOURCE block carrying the body
# (verified live against github-mcp-server v1.5.0 — Decision D16).
_FILE_METADATA = "successfully downloaded text file (SHA: abc123)"
_OK = {
    "content": [
        {"type": "text", "text": _FILE_METADATA},
        {
            "type": "resource",
            "resource": {
                "uri": "repo://o/r/contents/main.py",
                "mimeType": "text/plain; charset=utf-8",
                "text": "print('hi')\n",
            },
        },
    ],
    "isError": False,
}
# A DIRECTORY read has no resource block — the listing IS the text block.
_DIR_LISTING = '[{"type":"file","name":"main.py","path":"main.py"}]'
_OK_DIR = {"content": [{"type": "text", "text": _DIR_LISTING}], "isError": False}


def _tool(tool_result: dict[str, Any]) -> tuple[GitHubReadTool, FakeMcpClient]:
    client = FakeMcpClient(tool_result)
    return GitHubReadTool(client=client), client


def test_is_a_read_external_data_tool() -> None:
    tool, _ = _tool(_OK)
    assert isinstance(tool, ExternalDataTool)
    assert tool.access_mode is AccessMode.READ
    assert tool.tool_type == "mcp"
    assert tool.source == "github"
    assert isinstance(tool.name, str) and tool.name


def test_input_schema_requires_owner_repo_path() -> None:
    schema = _tool(_OK)[0].input_schema
    assert schema["type"] == "object"
    assert set(schema["required"]) == {"owner", "repo", "path"}


def test_call_invokes_get_file_contents_and_returns_the_file_body() -> None:
    tool, client = _tool(_OK)
    out = tool.call({"owner": "o", "repo": "r", "path": "main.py"})

    assert client.calls == [
        ("get_file_contents", {"owner": "o", "repo": "r", "path": "main.py"})
    ]
    # The BODY, not the "successfully downloaded" metadata line (D16).
    assert out["content"] == "print('hi')\n"
    assert out["truncated"] is False
    assert "error" not in out


def test_call_returns_a_directory_listing_from_the_text_block() -> None:
    tool, _ = _tool(_OK_DIR)
    out = tool.call({"owner": "o", "repo": "r", "path": "."})
    assert out["content"] == _DIR_LISTING
    assert "error" not in out


def test_call_truncates_an_oversized_file_body_and_flags_it() -> None:
    body = "x" * (MAX_CONTENT_CHARS + 500)
    tool, _ = _tool(
        {
            "content": [
                {"type": "text", "text": _FILE_METADATA},
                {"type": "resource", "resource": {"uri": "u", "text": body}},
            ],
            "isError": False,
        }
    )
    out = tool.call({"owner": "o", "repo": "r", "path": "big.txt"})
    assert len(out["content"]) == MAX_CONTENT_CHARS
    assert out["truncated"] is True


def test_call_returns_an_empty_body_for_a_genuinely_empty_file() -> None:
    # A 0-byte file is a legitimate answer, not a failure: it must come back as
    # empty content — not as the "successfully downloaded" status line, and not
    # as the binary error (both of which an empty body could be confused for).
    tool, _ = _tool(
        {
            "content": [
                {"type": "text", "text": _FILE_METADATA},
                {"type": "resource", "resource": {"uri": "u", "text": ""}},
            ],
            "isError": False,
        }
    )
    out = tool.call({"owner": "o", "repo": "r", "path": "empty.txt"})
    assert "error" not in out
    assert out["content"] == ""


def test_call_reports_a_binary_file_it_cannot_render_as_text() -> None:
    tool, _ = _tool(
        {
            "content": [
                {"type": "text", "text": "successfully downloaded binary file"},
                {
                    "type": "resource",
                    "resource": {
                        "uri": "repo://o/r/contents/logo.png",
                        "mimeType": "image/png",
                        "blob": "iVBORw0KGgo=",
                    },
                },
            ],
            "isError": False,
        }
    )
    out = tool.call({"owner": "o", "repo": "r", "path": "logo.png"})
    # No usable text: say so plainly rather than hand back base64 noise or a
    # silently-empty body the specialist would misread as "the file is empty".
    assert "error" in out
    assert "binary" in out["error"].lower()


def test_call_forwards_optional_ref() -> None:
    tool, client = _tool(_OK)
    tool.call({"owner": "o", "repo": "r", "path": "main.py", "ref": "dev"})
    assert client.calls[0][1]["ref"] == "dev"


def test_call_validates_required_params_without_calling_the_server() -> None:
    tool, client = _tool(_OK)
    out = tool.call({"owner": "o", "repo": "r"})  # missing path
    assert "error" in out
    assert client.calls == []


def test_call_maps_an_mcp_tool_error_to_a_correctable_error() -> None:
    tool, _ = _tool(
        {"content": [{"type": "text", "text": "not found"}], "isError": True}
    )
    out = tool.call({"owner": "o", "repo": "r", "path": "nope"})
    assert "error" in out
    assert "not found" in out["error"]


def test_describe_access_records_a_read_of_one_target() -> None:
    tool, _ = _tool(_OK)
    params = {"owner": "o", "repo": "r", "path": "main.py"}
    out = tool.call(params)
    access = tool.describe_access(params=params, result=out, at="2026-06-30T00:00:00Z")
    assert access.system == "github"
    assert access.access_mode == "read"
    assert access.records_accessed == 1
    assert "o/r" in access.scope and "main.py" in access.scope
    assert access.at == "2026-06-30T00:00:00Z"
