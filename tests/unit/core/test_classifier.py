"""Unit tests for the router classifier (Block 3e) — pure, no router/pipeline.

The classifier answers Decision J's two-question rubric via one cheap Haiku call
and returns a structured result (route + confidence + tokens). Parsing is
defensive: malformed model output becomes a zero-confidence sentinel so the
router can fall back to asking for clarification.
"""
from __future__ import annotations

import pytest

from chatbot.core.classifier import (
    LOW_CONFIDENCE_THRESHOLD,
    ROUTE_ORDER,
    ROUTER_SYSTEM_PREFIX,
    ClassifierResult,
    RouteClassifier,
    build_rubric,
    default_rubric,
)
from chatbot.core.router_config import RouterConfig
from tests.helpers import FakeLLMClient

_MODEL = "claude-haiku-4-5-20251001"


def _classifier(text: str) -> RouteClassifier:
    return RouteClassifier(
        llm_client=FakeLLMClient(text=text), model_id=_MODEL
    )


def test_classifies_fast() -> None:
    result = _classifier('{"route": "fast", "confidence": 0.95, "reason": "pure"}')
    out = result.classify("what is 2+2?")
    assert isinstance(out, ClassifierResult)
    assert out.route == "fast"
    assert out.confidence == 0.95
    assert out.reason == "pure"
    assert out.model == _MODEL


def test_classifies_react() -> None:
    out = _classifier(
        '{"route": "react", "confidence": 0.8, "reason": "needs data"}'
    ).classify("find open jira bugs")
    assert out.route == "react"


def test_classifies_deep() -> None:
    out = _classifier(
        '{"route": "deep", "confidence": 0.9, "reason": "plan-worthy"}'
    ).classify("migrate the service and write a rollout plan")
    assert out.route == "deep"


def test_passes_token_usage_through_for_costing() -> None:
    classifier = RouteClassifier(
        llm_client=FakeLLMClient(
            text='{"route": "fast", "confidence": 0.9, "reason": "x"}',
            input_tokens=33,
            output_tokens=7,
        ),
        model_id=_MODEL,
    )
    out = classifier.classify("hi")
    assert out.input_tokens == 33
    assert out.output_tokens == 7


def test_parses_json_wrapped_in_markdown_fences() -> None:
    text = '```json\n{"route": "react", "confidence": 0.7, "reason": "data"}\n```'
    out = _classifier(text).classify("look something up")
    assert out.route == "react"
    assert out.confidence == 0.7


def test_parses_json_embedded_in_prose() -> None:
    text = 'Here is my answer: {"route": "fast", "confidence": 0.88, "reason": "r"}.'
    out = _classifier(text).classify("define entropy")
    assert out.route == "fast"


def test_malformed_output_yields_a_zero_confidence_sentinel() -> None:
    out = _classifier("I think this should be fast, definitely.").classify("hmm")
    assert out.confidence == 0.0
    assert out.confidence < LOW_CONFIDENCE_THRESHOLD


def test_braces_with_invalid_json_yield_a_zero_confidence_sentinel() -> None:
    # a {...} span that is not valid JSON (unquoted keys) must not crash
    out = _classifier("{route: fast, confidence: high}").classify("q")
    assert out.confidence == 0.0


def test_parses_the_first_of_two_json_objects() -> None:
    # a greedy match would span both and fail; raw_decode takes the first.
    text = (
        '{"route": "fast", "confidence": 0.9, "reason": "a"} '
        '{"route": "deep", "confidence": 0.8, "reason": "b"}'
    )
    out = _classifier(text).classify("q")
    assert out.route == "fast"
    assert out.confidence == 0.9


def test_ignores_trailing_prose_containing_a_brace() -> None:
    text = '{"route": "react", "confidence": 0.7, "reason": "r"} (see note})'
    out = _classifier(text).classify("q")
    assert out.route == "react"
    assert out.confidence == 0.7


def test_bool_confidence_yields_a_zero_confidence_sentinel() -> None:
    # JSON true is an int subclass; the guard must reject it, not read it as 1.0
    out = _classifier(
        '{"route": "fast", "confidence": true, "reason": "x"}'
    ).classify("q")
    assert out.confidence == 0.0


def test_null_reason_becomes_empty_string_not_the_literal_none() -> None:
    out = _classifier(
        '{"route": "fast", "confidence": 0.9, "reason": null}'
    ).classify("q")
    assert out.reason == ""


def test_unknown_route_value_yields_a_zero_confidence_sentinel() -> None:
    out = _classifier(
        '{"route": "teleport", "confidence": 0.99, "reason": "nonsense"}'
    ).classify("do a thing")
    assert out.confidence == 0.0


def test_non_numeric_confidence_yields_a_zero_confidence_sentinel() -> None:
    out = _classifier(
        '{"route": "fast", "confidence": "high", "reason": "x"}'
    ).classify("q")
    assert out.confidence == 0.0


def test_confidence_is_clamped_to_unit_interval() -> None:
    out = _classifier(
        '{"route": "fast", "confidence": 1.7, "reason": "overconfident"}'
    ).classify("q")
    assert out.confidence == 1.0


# --- rubric composition (strategy-shape grounding, config/router.yaml) -----


def test_default_rubric_carries_the_questions_and_the_configured_shapes() -> None:
    rubric = default_rubric()
    assert ROUTER_SYSTEM_PREFIX in rubric
    assert "Q1." in rubric and "Q2." in rubric  # grounding augments, never replaces
    for route, shape in RouterConfig.from_file().strategy_shapes.items():
        assert f"- {route}: {shape}" in rubric


def test_shapes_render_in_canonical_order_so_the_prompt_is_stable() -> None:
    # A set's iteration order would make the system prompt (and the audit hash
    # of what the classifier was told) vary between runs.
    rubric = build_rubric({r: f"shape-{r}" for r in reversed(ROUTE_ORDER)})
    positions = [rubric.index(f"- {route}: ") for route in ROUTE_ORDER]
    assert positions == sorted(positions)


def test_an_empty_shape_mapping_yields_the_ungrounded_baseline_rubric() -> None:
    rubric = build_rubric({})
    assert "Q1." in rubric and "For grounding" not in rubric


def test_shapes_that_do_not_cover_every_route_fail_fast() -> None:
    # A typo'd or missing key must not silently ship a degraded prompt.
    with pytest.raises(ValueError, match="exactly"):
        build_rubric({"fast": "a", "react": "b"})
    with pytest.raises(ValueError, match="exactly"):
        build_rubric({"fast": "a", "react": "b", "deep": "c", "extra": "d"})


def test_the_classifier_sends_the_configured_rubric_by_default() -> None:
    client = FakeLLMClient(text='{"route": "fast", "confidence": 0.9, "reason": "x"}')
    RouteClassifier(llm_client=client, model_id=_MODEL).classify("q")
    assert client.calls[0]["system"] == default_rubric()


def test_a_blank_shape_fails_fast_rather_than_dangling_in_the_prompt() -> None:
    with pytest.raises(ValueError, match="blank"):
        build_rubric({"fast": "a", "react": "   ", "deep": "c"})
