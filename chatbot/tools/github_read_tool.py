"""GitHubReadTool — read repo contents via WS1's own MCP client (block 4b).

A READ :class:`~chatbot.tools.interface.ExternalDataTool` wrapping the
github-mcp-server's ``get_file_contents``. The deep agent uses it to read a repo
while understanding it; the react loop records a read-only ExternalDataAccess for
each call (the audit of what external data was touched). The MCP client is
injected, so this tool is source-agnostic about how the server is reached — and
unit-tests offline over a fake transport.

Reading never opens the write gate: this is access_mode READ, distinct from the
gated github_write_tool (Decision K).
"""
from __future__ import annotations

from typing import Any

from chatbot.tools.interface import AccessMode
from chatbot.tools.mcp_client import (
    McpError,
    McpToolClient,
    extract_resource_text,
    extract_text_content,
)
from chatbot.tracing.schema import ExternalDataAccess

_NAME = "github_get_file_contents"
_SYSTEM = "github"
_MCP_TOOL = "get_file_contents"

# A file body goes straight into the model's context (the react loop feeds the
# whole observation back as JSON), so an unbounded repo file would be an
# unbounded prompt. Generous, but a real ceiling — and truncation is always
# flagged rather than silent.
MAX_CONTENT_CHARS = 100_000


def _resource_blocks(result: dict[str, Any]) -> list[dict[str, Any]]:
    """The inner resource mappings of the result's embedded resource blocks.

    Their presence is what distinguishes a FILE read from a directory listing;
    whether they carry ``text`` is what distinguishes a text file from a binary.
    """
    blocks = result.get("content")
    if not isinstance(blocks, list):
        return []
    return [
        block["resource"]
        for block in blocks
        if isinstance(block, dict)
        and block.get("type") == "resource"
        and isinstance(block.get("resource"), dict)
    ]


class GitHubReadTool:
    def __init__(self, *, client: McpToolClient) -> None:
        self._client = client

    @property
    def name(self) -> str:
        return _NAME

    @property
    def description(self) -> str:
        return (
            "Read a file or directory from a GitHub repository. Provide the repo "
            "owner, name, and the path to read; optionally a git ref (branch, tag, "
            "or commit SHA). Returns the file's text (or a directory listing); a "
            "very large file comes back truncated, flagged by 'truncated': true."
        )

    @property
    def access_mode(self) -> AccessMode:
        return AccessMode.READ

    @property
    def tool_type(self) -> str:
        return "mcp"

    @property
    def source(self) -> str:
        return _SYSTEM

    @property
    def input_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "owner": {"type": "string", "description": "Repository owner."},
                "repo": {"type": "string", "description": "Repository name."},
                "path": {
                    "type": "string",
                    "description": "Path to a file or directory in the repo.",
                },
                "ref": {
                    "type": "string",
                    "description": "Optional git ref (branch, tag, or commit SHA).",
                },
            },
            "required": ["owner", "repo", "path"],
        }

    def call(self, params: dict[str, Any]) -> dict[str, Any]:
        # Validate at the boundary and return a correctable error rather than
        # calling the server with missing coordinates.
        arguments = {}
        for key in ("owner", "repo", "path"):
            value = params.get(key)
            if not isinstance(value, str) or not value:
                return {"error": f"{key} is required and must be a non-empty string"}
            arguments[key] = value
        ref = params.get("ref")
        if isinstance(ref, str) and ref:
            arguments["ref"] = ref

        try:
            result = self._client.call_tool(_MCP_TOOL, arguments)
        except McpError as exc:
            return {"error": str(exc)}

        text = extract_text_content(result)
        if result.get("isError"):
            return {"error": text or "github read failed"}

        # A FILE comes back as a status line in the text blocks plus the body in
        # an embedded resource; a DIRECTORY listing is the text block itself
        # (there is no resource). Returning the status line as if it were the
        # file's content is Decision D16's bug.
        resources = _resource_blocks(result)
        if not resources:
            content = text  # a directory listing IS the text block
        elif any(isinstance(res.get("text"), str) for res in resources):
            # A text file. Its body is authoritative even when EMPTY: a 0-byte
            # file is a legitimate answer, so this must not fall back to the
            # status line, nor be mistaken for the binary case below.
            content = extract_resource_text(result)
        else:
            # A resource carrying no text is a binary blob: say so rather than
            # hand back base64 noise or an empty string read as "it's empty".
            return {
                "error": (
                    f"{arguments['path']} is a binary file; its contents cannot "
                    "be read as text"
                )
            }
        truncated = len(content) > MAX_CONTENT_CHARS
        return {
            "owner": arguments["owner"],
            "repo": arguments["repo"],
            "path": arguments["path"],
            "content": content[:MAX_CONTENT_CHARS],
            "truncated": truncated,
        }

    def describe_access(
        self, *, params: dict[str, Any], result: dict[str, Any], at: str
    ) -> ExternalDataAccess:
        """Describe this read for the trace's external_data_access block."""
        scope = (
            f"{params.get('owner', '')}/{params.get('repo', '')}"
            f"/{params.get('path', '')}"
        )
        return ExternalDataAccess(
            system=_SYSTEM,
            access_mode=self.access_mode.value,
            scope=scope,
            records_accessed=0 if "error" in result else 1,
            data_classification="internal",
            at=at,
        )
