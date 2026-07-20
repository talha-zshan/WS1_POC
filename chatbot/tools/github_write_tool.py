"""The gated GitHub WRITE tools — WS1's MCP client behind Decision K's gate.

Block 4b built the pattern with :class:`GitHubWriteTool` (create_issue); the
flagship block adds the three writes the D12 journey needs — create a branch,
push files onto it, open the pull request. Every one is an
:class:`~chatbot.tools.interface.ActionTool`: the react loop records both a
ToolCall and a linked ``ActionTaken`` per call, so each write appears in the
trace's ``actions_taken`` block. All are ``access_mode`` WRITE, so the loop
will not even call them unless the write gate is open — and the gate is opened
only by the lead after the human approves a plan that lists the writes.

All four writes are reversible (issue closed, branch deleted, pushed branch
deleted, PR closed), which each ActionTaken records for a reviewer's
blast-radius read. ``push_files`` carries model-generated paths, so it rejects
any unsafe path (``chatbot.validation.paths``) before anything reaches the
MCP server — the flagship guard for ``extract_files``'s documented
paths-returned-unvalidated contract.
"""
from __future__ import annotations

from typing import Any

from chatbot.tools.interface import AccessMode
from chatbot.tools.mcp_client import McpError, McpToolClient, extract_text_content
from chatbot.tracing.schema import ActionTaken
from chatbot.validation.paths import check_relative_path

_NAME = "github_create_issue"
_SYSTEM = "github"
_OPERATION = "create_issue"
_MCP_TOOL = "create_issue"

# push_files writes commits straight onto a branch, so a protected branch here
# would collapse D12's two-gate model (plan approval, then a human merging the
# PR) down to one — the agent could commit to main without a PR. A code guard,
# not server-side branch protection, because the POC repo may not have it set.
_PROTECTED_PUSH_BRANCHES = frozenset({"main", "master"})


def _require_strings(
    params: dict[str, Any], keys: tuple[str, ...]
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """Collect required non-empty string params, or a correctable error."""
    arguments: dict[str, Any] = {}
    for key in keys:
        value = params.get(key)
        if not isinstance(value, str) or not value:
            return {}, {"error": f"{key} is required and must be a non-empty string"}
        arguments[key] = value
    return arguments, None


def _call_mcp(
    client: McpToolClient, tool: str, arguments: dict[str, Any]
) -> tuple[str, dict[str, Any] | None]:
    """Invoke an MCP tool; return its text, or a correctable error dict."""
    try:
        result = client.call_tool(tool, arguments)
    except McpError as exc:
        return "", {"error": str(exc)}
    text = extract_text_content(result)
    if result.get("isError"):
        return "", {"error": text or f"github {tool} failed"}
    return text, None


class GitHubWriteTool:
    def __init__(self, *, client: McpToolClient) -> None:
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
        arguments, invalid = _require_strings(params, ("owner", "repo", "title"))
        if invalid:
            return invalid
        body = params.get("body")
        if isinstance(body, str) and body:
            arguments["body"] = body

        text, failed = _call_mcp(self._client, _MCP_TOOL, arguments)
        if failed:
            return failed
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


class _GitHubBranchScopedWrite:
    """Shared identity + ActionTaken shape for writes targeting owner/repo@branch."""

    _operation: str = ""

    def __init__(self, *, client: McpToolClient) -> None:
        self._client = client

    @property
    def access_mode(self) -> AccessMode:
        return AccessMode.WRITE

    @property
    def tool_type(self) -> str:
        return "mcp"

    @property
    def source(self) -> str:
        return _SYSTEM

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
        target = (
            f"{params.get('owner', '')}/{params.get('repo', '')}"
            f"@{params.get('branch', '')}"
        )
        failed = "error" in result
        return ActionTaken(
            system=_SYSTEM,
            operation=self._operation,
            target=target,
            result_status="error" if failed else "success",
            result_ref=None,
            error=result.get("error") if failed else None,
            invoked_by_agent=invoked_by_agent,
            step_id=step_id,
            at=at,
            # A branch (and everything pushed to it) can be deleted again.
            reversible=True,
            access_mode=self.access_mode.value,
            tool_call_ref=tool_call_ref,
        )


class GitHubCreateBranchTool(_GitHubBranchScopedWrite):
    """Create a branch — the first write of the D12 journey (new branch, never main)."""

    _operation = "create_branch"

    @property
    def name(self) -> str:
        return "github_create_branch"

    @property
    def description(self) -> str:
        return (
            "Create a new branch on a GitHub repository. Provide the repo "
            "owner, name, and the new branch name; optionally from_branch to "
            "branch from (defaults to the repository's default branch). "
            "Creates a real branch — only for writes the approved plan calls for."
        )

    @property
    def input_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "owner": {"type": "string", "description": "Repository owner."},
                "repo": {"type": "string", "description": "Repository name."},
                "branch": {"type": "string", "description": "New branch name."},
                "from_branch": {
                    "type": "string",
                    "description": "Source branch (default: repo default branch).",
                },
            },
            "required": ["owner", "repo", "branch"],
        }

    def call(self, params: dict[str, Any]) -> dict[str, Any]:
        arguments, invalid = _require_strings(params, ("owner", "repo", "branch"))
        if invalid:
            return invalid
        from_branch = params.get("from_branch")
        if isinstance(from_branch, str) and from_branch:
            arguments["from_branch"] = from_branch

        text, failed = _call_mcp(self._client, "create_branch", arguments)
        if failed:
            return failed
        return {
            "owner": arguments["owner"],
            "repo": arguments["repo"],
            "branch": arguments["branch"],
            "result": text,
        }


class GitHubPushFilesTool(_GitHubBranchScopedWrite):
    """Push files to a branch — the write that carries model-generated paths.

    ``files`` is a ``{path: contents}`` object, deliberately the same shape
    :func:`~chatbot.strategies.deep_agent.agents.writer.extract_files`
    produces. Every path is checked through ``check_relative_path`` before
    anything is sent: one unsafe path rejects the whole call, server untouched.
    """

    _operation = "push_files"

    @property
    def name(self) -> str:
        return "github_push_files"

    @property
    def description(self) -> str:
        return (
            "Push one or more files to a branch of a GitHub repository as a "
            "single commit. Provide owner, repo, branch, a commit message, and "
            "files as an object mapping relative file paths to full file "
            "contents. Writes real files — only for writes the approved plan "
            "calls for, and never to the default branch."
        )

    @property
    def input_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "owner": {"type": "string", "description": "Repository owner."},
                "repo": {"type": "string", "description": "Repository name."},
                "branch": {"type": "string", "description": "Target branch."},
                "message": {"type": "string", "description": "Commit message."},
                "files": {
                    "type": "object",
                    "description": (
                        "Object mapping relative file paths to complete file "
                        "contents."
                    ),
                    "additionalProperties": {"type": "string"},
                },
            },
            "required": ["owner", "repo", "branch", "message", "files"],
        }

    def call(self, params: dict[str, Any]) -> dict[str, Any]:
        arguments, invalid = _require_strings(
            params, ("owner", "repo", "branch", "message")
        )
        if invalid:
            return invalid
        if arguments["branch"].strip().lower() in _PROTECTED_PUSH_BRANCHES:
            return {
                "error": (
                    f"refusing to push directly to protected branch "
                    f"{arguments['branch']!r} — push to a new branch and open a "
                    "pull request instead"
                )
            }
        files = params.get("files")
        if not isinstance(files, dict) or not files:
            return {
                "error": "files must be a non-empty object of {path: contents}"
            }
        mcp_files: list[dict[str, str]] = []
        for path, content in files.items():
            path_text = str(path)
            reason = check_relative_path(path_text)
            if reason is not None:
                return {"error": f"unsafe file path {path_text!r}: {reason}"}
            if not isinstance(content, str):
                return {"error": f"file content must be a string: {path_text!r}"}
            mcp_files.append({"path": path_text, "content": content})
        arguments["files"] = mcp_files

        text, failed = _call_mcp(self._client, "push_files", arguments)
        if failed:
            return failed
        return {
            "owner": arguments["owner"],
            "repo": arguments["repo"],
            "branch": arguments["branch"],
            "pushed": sorted(item["path"] for item in mcp_files),
            "result": text,
        }


class GitHubCreatePullRequestTool(_GitHubBranchScopedWrite):
    """Open a pull request — the journey's final write; the human merge is gate two."""

    _operation = "create_pull_request"

    @property
    def name(self) -> str:
        return "github_create_pull_request"

    @property
    def description(self) -> str:
        return (
            "Open a pull request on a GitHub repository. Provide owner, repo, "
            "title, head (the branch with the changes), and base (the branch "
            "to merge into); optionally a body describing the change. Opens a "
            "real PR — only for writes the approved plan calls for."
        )

    @property
    def input_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "owner": {"type": "string", "description": "Repository owner."},
                "repo": {"type": "string", "description": "Repository name."},
                "title": {"type": "string", "description": "Pull request title."},
                "head": {
                    "type": "string",
                    "description": "Branch containing the changes.",
                },
                "base": {
                    "type": "string",
                    "description": "Branch to merge the changes into.",
                },
                "body": {
                    "type": "string",
                    "description": "Optional pull request description.",
                },
            },
            "required": ["owner", "repo", "title", "head", "base"],
        }

    def call(self, params: dict[str, Any]) -> dict[str, Any]:
        arguments, invalid = _require_strings(
            params, ("owner", "repo", "title", "head", "base")
        )
        if invalid:
            return invalid
        body = params.get("body")
        if isinstance(body, str) and body:
            arguments["body"] = body

        text, failed = _call_mcp(self._client, "create_pull_request", arguments)
        if failed:
            return failed
        return {
            "owner": arguments["owner"],
            "repo": arguments["repo"],
            "title": arguments["title"],
            "head": arguments["head"],
            "base": arguments["base"],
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
        target = (
            f"{params.get('owner', '')}/{params.get('repo', '')}"
            f":{params.get('head', '')}->{params.get('base', '')}"
        )
        failed = "error" in result
        return ActionTaken(
            system=_SYSTEM,
            operation=self._operation,
            target=target,
            result_status="error" if failed else "success",
            result_ref=None,
            error=result.get("error") if failed else None,
            invoked_by_agent=invoked_by_agent,
            step_id=step_id,
            at=at,
            # An opened pull request can be closed again.
            reversible=True,
            access_mode=self.access_mode.value,
            tool_call_ref=tool_call_ref,
        )
