"""Metric computation for evaluation.

All functions are pure: they take case results/outputs and return floats.
"""
import re
from difflib import SequenceMatcher
from typing import Dict, List, Optional, Sequence

from evaluation.types import AgentOutput, CaseResult, Citation


def _normalize(text: str) -> str:
    """Lowercase and collapse whitespace for comparisons."""
    return re.sub(r"\s+", " ", text.lower()).strip()


def token_f1(prediction: str, reference: str) -> float:
    """Token-level F1 between prediction and reference text."""
    pred_tokens = set(_normalize(prediction).split())
    ref_tokens = set(_normalize(reference).split())
    if not pred_tokens or not ref_tokens:
        return 0.0
    overlap = pred_tokens & ref_tokens
    precision = len(overlap) / len(pred_tokens)
    recall = len(overlap) / len(ref_tokens)
    if precision + recall == 0:
        return 0.0
    return 2 * precision * recall / (precision + recall)


def sequence_similarity(prediction: str, reference: str) -> float:
    """Character-level similarity ratio (0-1)."""
    return SequenceMatcher(None, _normalize(prediction), _normalize(reference)).ratio()


def coverage_score(output: str, must_include: Sequence[str]) -> float:
    """Fraction of required substrings present in output."""
    if not must_include:
        return 1.0
    normalized = _normalize(output)
    hits = sum(1 for item in must_include if _normalize(item) in normalized)
    return hits / len(must_include)


def forbidden_hit_rate(output: str, must_not_include: Sequence[str]) -> float:
    """Fraction of forbidden substrings found in output (lower is better)."""
    if not must_not_include:
        return 0.0
    normalized = _normalize(output)
    hits = sum(1 for item in must_not_include if _normalize(item) in normalized)
    return hits / len(must_not_include)


def citation_metrics(citations: List[Citation]) -> Dict[str, float]:
    """Compute citation quality metrics."""
    total = len(citations)
    if total == 0:
        return {
            "citation_count": 0.0,
            "citation_verification_rate": 0.0,
            "citation_url_rate": 0.0,
        }
    verified = sum(1 for c in citations if c.verified)
    with_url = sum(1 for c in citations if c.url)
    return {
        "citation_count": float(total),
        "citation_verification_rate": verified / total,
        "citation_url_rate": with_url / total,
    }


def tool_metrics(tool_calls: Sequence) -> Dict[str, float]:
    """Compute tool-use metrics from recorded tool calls."""
    total = len(tool_calls)
    if total == 0:
        return {
            "tool_call_count": 0.0,
            "tool_success_rate": 0.0,
            "tool_total_cost_usd": 0.0,
            "tool_total_latency_ms": 0.0,
        }
    successes = sum(1 for t in tool_calls if t.success)
    cost = sum(t.cost_usd for t in tool_calls)
    latency = sum(t.latency_ms for t in tool_calls)
    return {
        "tool_call_count": float(total),
        "tool_success_rate": successes / total,
        "tool_total_cost_usd": cost,
        "tool_total_latency_ms": latency,
    }


def answer_accuracy(output: AgentOutput, expected_answer: Optional[str]) -> float:
    """Accuracy of the answer vs expected answer.

    Uses max of token F1 and sequence similarity when reference exists.
    """
    if not expected_answer:
        return 1.0  # Nothing to compare against; neutral
    return max(
        token_f1(output.answer, expected_answer),
        sequence_similarity(output.answer, expected_answer),
    )


def aggregate(values: List[float]) -> Dict[str, float]:
    """Aggregate a list of floats into summary stats."""
    if not values:
        return {"mean": 0.0, "min": 0.0, "max": 0.0, "count": 0}
    return {
        "mean": sum(values) / len(values),
        "min": min(values),
        "max": max(values),
        "count": len(values),
    }
