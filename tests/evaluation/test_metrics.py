"""Tests for evaluation metrics."""
import pytest

from evaluation.metrics import (
    aggregate,
    answer_accuracy,
    citation_metrics,
    coverage_score,
    forbidden_hit_rate,
    sequence_similarity,
    token_f1,
    tool_metrics,
)
from evaluation.types import AgentOutput, Citation, ToolCall


def test_token_f1_identical():
    assert token_f1("hello world", "hello world") == 1.0


def test_token_f1_disjoint():
    assert token_f1("aaa bbb", "ccc ddd") == 0.0


def test_token_f1_partial():
    score = token_f1("the cat sat", "the dog sat")
    assert 0.0 < score < 1.0


def test_sequence_similarity():
    assert sequence_similarity("hello", "hello") == 1.0
    assert sequence_similarity("hello", "world") < 0.5


def test_coverage_score():
    out = "The robotics market in India is growing"
    assert coverage_score(out, ["robotics", "India"]) == 1.0
    assert coverage_score(out, ["robotics", "Japan"]) == 0.5
    assert coverage_score(out, []) == 1.0


def test_forbidden_hit_rate():
    out = "this contains fake claim"
    assert forbidden_hit_rate(out, ["fake claim"]) == 1.0
    assert forbidden_hit_rate(out, ["other"]) == 0.0
    assert forbidden_hit_rate(out, []) == 0.0


def test_citation_metrics_empty():
    m = citation_metrics([])
    assert m["citation_count"] == 0.0
    assert m["citation_verification_rate"] == 0.0


def test_citation_metrics_mixed():
    cites = [
        Citation(source_id="a", url="http://x.com", verified=True),
        Citation(source_id="b", url=None, verified=False),
    ]
    m = citation_metrics(cites)
    assert m["citation_count"] == 2.0
    assert m["citation_verification_rate"] == 0.5
    assert m["citation_url_rate"] == 0.5


def test_tool_metrics():
    calls = [
        ToolCall(tool_name="a", success=True, cost_usd=0.1, latency_ms=50),
        ToolCall(tool_name="b", success=False, cost_usd=0.2, latency_ms=100),
    ]
    m = tool_metrics(calls)
    assert m["tool_call_count"] == 2.0
    assert m["tool_success_rate"] == 0.5
    assert m["tool_total_cost_usd"] == pytest.approx(0.3)


def test_tool_metrics_empty():
    m = tool_metrics([])
    assert m["tool_success_rate"] == 0.0


def test_answer_accuracy_no_reference():
    out = AgentOutput(query="q", answer="anything")
    assert answer_accuracy(out, None) == 1.0


def test_answer_accuracy_match():
    out = AgentOutput(query="q", answer="Elon Musk is CEO of Tesla")
    assert answer_accuracy(out, "Elon Musk is CEO of Tesla") > 0.8


def test_aggregate():
    agg = aggregate([1.0, 2.0, 3.0])
    assert agg["mean"] == 2.0
    assert agg["min"] == 1.0
    assert agg["max"] == 3.0
    assert agg["count"] == 3
