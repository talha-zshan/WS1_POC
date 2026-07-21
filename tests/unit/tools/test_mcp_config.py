"""Unit tests for the MCP server config loader (config/mcp.yaml).

Only the connection spec is config-driven; these cover parsing, the stdio
launch-param shape, and the fail-fast on a missing required env var (which must
never echo a secret value). No MCP server is spawned.
"""
from __future__ import annotations

import textwrap
from pathlib import Path

import pytest

from chatbot.tools.mcp_config import McpConfig

_ONE_SERVER = """
    version: "test"
    servers:
      github:
        command: docker
        args: [run, -i, --rm, -e, GITHUB_PERSONAL_ACCESS_TOKEN, img@sha256:abc, stdio]
        required_env: [GITHUB_PERSONAL_ACCESS_TOKEN]
"""


def _cfg(tmp_path: Path, body: str) -> McpConfig:
    path = tmp_path / "mcp.yaml"
    path.write_text(textwrap.dedent(body))
    return McpConfig.from_file(path)


def test_server_names_lists_declared_servers(tmp_path: Path) -> None:
    assert _cfg(tmp_path, _ONE_SERVER).server_names() == ("github",)


def test_build_server_params_shape_and_env_passthrough(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("WS1_TEST_MARKER", "1")
    params = _cfg(tmp_path, _ONE_SERVER).build_server_params("github")
    assert params.command == "docker"
    assert params.args[0] == "run" and params.args[-1] == "stdio"
    # the PAT var name is on the argv (the -e form), but never a secret value
    assert "GITHUB_PERSONAL_ACCESS_TOKEN" in params.args
    # the whole process env is forwarded so `docker run -e VAR` picks the secret up
    assert params.env is not None and params.env.get("WS1_TEST_MARKER") == "1"


def test_build_server_params_unknown_server_errors(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="unknown MCP server"):
        _cfg(tmp_path, _ONE_SERVER).build_server_params("nope")


def test_require_env_raises_and_names_only_the_variable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("GITHUB_PERSONAL_ACCESS_TOKEN", raising=False)
    with pytest.raises(RuntimeError) as exc:
        _cfg(tmp_path, _ONE_SERVER).require_env("github")
    message = str(exc.value)
    assert "GITHUB_PERSONAL_ACCESS_TOKEN" in message  # names the missing var
    assert "=" not in message  # never a "VAR=value" form — no secret leak


def test_require_env_passes_when_set(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GITHUB_PERSONAL_ACCESS_TOKEN", "secret")
    _cfg(tmp_path, _ONE_SERVER).require_env("github")  # no raise


def test_missing_servers_mapping_errors(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="no 'servers'"):
        _cfg(tmp_path, "version: 'x'\n")


def test_non_mapping_document_errors(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="must be a mapping"):
        _cfg(tmp_path, "- not\n- a\n- mapping\n")


def test_missing_command_errors(tmp_path: Path) -> None:
    cfg = _cfg(
        tmp_path,
        """
        version: "test"
        servers:
          github:
            args: [run]
        """,
    )
    with pytest.raises(ValueError, match="no 'command'"):
        cfg.build_server_params("github")


def test_null_args_and_required_env_degrade_to_empty(tmp_path: Path) -> None:
    # present-but-null YAML fields (`args:` / `required_env:`) must not raise a
    # raw TypeError — they degrade to empty lists.
    cfg = _cfg(
        tmp_path,
        """
        version: "test"
        servers:
          github:
            command: docker
            args:
            required_env:
        """,
    )
    assert cfg.build_server_params("github").args == []
    cfg.require_env("github")  # no vars required -> no raise


def test_non_list_required_env_errors(tmp_path: Path) -> None:
    # a bare string where a list is expected must be a clear error, not a
    # per-character iteration ("G is not set...", "I is not set...").
    cfg = _cfg(
        tmp_path,
        """
        version: "test"
        servers:
          github:
            command: docker
            required_env: GITHUB_PERSONAL_ACCESS_TOKEN
        """,
    )
    with pytest.raises(ValueError, match="must be a list"):
        cfg.require_env("github")
