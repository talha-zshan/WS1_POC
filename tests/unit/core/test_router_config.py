"""Unit tests for RouterConfig — the classifier's shape grounding as config.

``config/router.yaml`` holds one shape description per route. The loader's job is
narrow: read the mapping, reject anything malformed with a named error (never a
raw TypeError/KeyError), and hand the classifier plain strings. Route-name
coverage is validated by the classifier, which owns the route vocabulary.
"""
from __future__ import annotations

import textwrap
from pathlib import Path

import pytest

from chatbot.core.router_config import RouterConfig

_VALID = textwrap.dedent(
    """
    version: "2026-07-29"
    strategy_shapes:
      fast: one reply, nothing to look up
      react: a short direct errand
      deep: >-
        substantial multi-step work
        worth agreeing first
    """
)


def _write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "router.yaml"
    path.write_text(text, encoding="utf-8")
    return path


def test_loads_a_shape_per_route(tmp_path: Path) -> None:
    shapes = RouterConfig.from_file(_write(tmp_path, _VALID)).strategy_shapes
    assert set(shapes) == {"fast", "react", "deep"}
    assert shapes["fast"] == "one reply, nothing to look up"


def test_a_folded_block_becomes_one_flat_line(tmp_path: Path) -> None:
    # YAML folding is an editing convenience; the prompt must not carry the
    # accidental newline/indentation it leaves behind.
    shapes = RouterConfig.from_file(_write(tmp_path, _VALID)).strategy_shapes
    assert shapes["deep"] == "substantial multi-step work worth agreeing first"


def test_the_shipped_config_is_loadable() -> None:
    # The real config/router.yaml is what production routes on — a broken one is
    # a startup failure, so the suite must notice it here.
    assert RouterConfig.from_file().strategy_shapes["deep"]


def test_strategy_shapes_are_copied_so_a_caller_cannot_mutate_the_config(
    tmp_path: Path,
) -> None:
    config = RouterConfig.from_file(_write(tmp_path, _VALID))
    config.strategy_shapes["fast"] = "tampered"
    assert config.strategy_shapes["fast"] == "one reply, nothing to look up"


def test_a_missing_strategy_shapes_block_is_a_named_error(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="strategy_shapes"):
        RouterConfig.from_file(_write(tmp_path, 'version: "1"\n'))


def test_a_non_mapping_document_is_a_named_error(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="must be a mapping"):
        RouterConfig.from_file(_write(tmp_path, "- just\n- a list\n"))


def test_a_null_or_non_string_shape_is_a_named_error(tmp_path: Path) -> None:
    # `fast:` with nothing after it parses to None — an empty prompt line, not
    # an intentional config, so it must be rejected by name.
    null_shape = 'strategy_shapes:\n  fast:\n  react: x\n  deep: y\n'
    with pytest.raises(ValueError, match="'fast'"):
        RouterConfig.from_file(_write(tmp_path, null_shape))

    blank_shape = 'strategy_shapes:\n  fast: "   "\n  react: x\n  deep: y\n'
    with pytest.raises(ValueError, match="'fast'"):
        RouterConfig.from_file(_write(tmp_path, blank_shape))

    listy_shape = "strategy_shapes:\n  fast: [a, b]\n  react: x\n  deep: y\n"
    with pytest.raises(ValueError, match="'fast'"):
        RouterConfig.from_file(_write(tmp_path, listy_shape))


def test_a_non_string_route_key_is_a_named_error(tmp_path: Path) -> None:
    # YAML reads a bare `yes:` as the boolean True; stringifying it would defer
    # the failure to the classifier and lose which key was actually wrong.
    boolean_key = "strategy_shapes:\n  yes: a\n  react: x\n  deep: y\n"
    with pytest.raises(ValueError, match="route key must be a string"):
        RouterConfig.from_file(_write(tmp_path, boolean_key))
