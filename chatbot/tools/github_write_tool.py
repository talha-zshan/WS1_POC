"""GitHubWriteTool — open a GitHub issue via WS1's MCP client (block 4b).

The POC's one gated WRITE tool (Decision K). It is an
:class:`~chatbot.tools.interface.ActionTool`: the react loop records both a
ToolCall and a linked ``ActionTaken`` for each call, so the issue WS1 opened
appears in the trace's ``actions_taken`` block. It is ``access_mode`` WRITE, so
the loop will not even call it unless the write gate is open — the gate is opened
only by the lead after the human approves a plan that lists the write.

Creating an issue is reversible (it can be closed), which the ActionTaken records
for a reviewer's blast-radius read.
"""
from __future__ import annotations

from typing import Any

from chatbot.tools.interface import AccessMode
from chatbot.tools.mcp_client import McpClient, McpError, extract_text_content
from chatbot.tracing.schema import ActionTaken

_NAME = "github_create_issue"
_SYSTEM = "github"
_OPERATION = "create_issue"
_MCP_TOOL = "create_issue"


class GitHubWriteTool:
    def __init__(self, *, client: McpClient) -> None:
        self._client = client

    @property
    def name(self) -> str:
        return _NAME

    @property
    def description(self) -> str:
        return (
            "Open an issue on a GitHub repository. Provide the repo owner, name, "
            "and issue title; optionally a body. Creates a real issue — only use "
            "it for writes the user's approved plan calls for."
        )

    @property
    def access_mode(self) -> AccessMode:
        return AccessMode.WRITE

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
                "title": {"type": "string", "description": "Issue title."},
                "body": {"type": "string", "description": "Optional issue body."},
            },
            "required": ["owner", "repo", "title"],
        }

    def call(self, params: dict[str, Any]) -> dict[str, Any]:
        arguments = {}
        for key in ("owner", "repo", "title"):
            value = params.get(key)
            if not isinstance(value, str) or not value:
                return {"error": f"{key} is required and must be a non-empty string"}
            arguments[key] = value
        body = params.get("body")
        if isinstance(body, str) and body:
            arguments["body"] = body

        try:
            result = self._client.call_tool(_MCP_TOOL, arguments)
        except McpError as exc:
            return {"error": str(exc)}

        text = extract_text_content(result)
        if result.get("isError"):
            return {"error": text or "github create_issue failed"}
        return {
            "owner": arguments["owner"],
            "repo": arguments["repo"],
            "title": arguments["title"],
            "result": text,
        }

    def describe_action(
        self,
        *,
        params: dict[str, Any],
        result: dict[str, Any],
        at: str,
        tool_call_ref: str,
        invoked_by_agent: str,
        step_id: int | None,
    ) -> ActionTaken:
        """Build the actions_taken record for this write (Decision K)."""
        target = f"{params.get('owner', '')}/{params.get('repo', '')}"
        failed = "error" in result
        return ActionTaken(
            system=_SYSTEM,
            operation=_OPERATION,
            target=target,
            result_status="error" if failed else "success",
            # The linked ToolCall (tool_call_ref) carries the full result blob;
            # the action need not duplicate it.
            result_ref=None,
            error=result.get("error") if failed else None,
            invoked_by_agent=invoked_by_agent,
            step_id=step_id,
            at=at,
            # An opened issue can be closed again.
            reversible=True,
            access_mode=self.access_mode.value,
            tool_call_ref=tool_call_ref,
        )
