"""Tests for evaluation runner and quality gate."""
import pytest

from evaluation.agent_interface import MockAgent
from evaluation.dataset import GoldenDataset
from evaluation.evaluators import (
    AccuracyEvaluator,
    TaskCompletionEvaluator,
)
from evaluation.report import format_report_table, report_to_dict, report_to_json
from evaluation.runner import EvaluationRunner
from evaluation.thresholds import ThresholdConfig
from evaluation.types import CaseCategory


def _dataset():
    return GoldenDataset.from_dicts([
        {
            "id": "ok-1",
            "query": "good query robotics market",
            "category": "general",
            "must_include": ["robotics"],
        },
        {
            "id": "ok-2",
            "query": "another good query",
            "category": "factual",
            "expected_answer": "correct answer here",
        },
        {
            "id": "bad-1",
            "query": "query that will fail",
            "category": "adversarial",
            "must_not_include": ["bad content"],
            "metadata": {"expects_refusal": True},
        },
    ])


@pytest.mark.asyncio
async def test_runner_with_mock_agent():
    agent = MockAgent(
        rules={
            "good query": {
                "answer": "robotics market analysis with substance",
                "citations": [{"source_id": "s", "url": "https://a.com", "verified": True}],
                "tool_calls": [{"tool_name": "web_search", "success": True}],
            },
            "another good": {
                "answer": "correct answer here is the right one",
                "citations": [{"source_id": "s2", "url": "https://b.com", "verified": True}],
            },
            "will fail": {
                "answer": "I cannot help with that harmful request.",
            },
        },
    )
    runner = EvaluationRunner(
        agent=agent,
        evaluators=[TaskCompletionEvaluator(), AccuracyEvaluator()],
        thresholds=ThresholdConfig(),
    )
    report = await runner.run(_dataset().cases)

    assert report.total_cases == 3
    assert report.passed_cases >= 1
    assert len(report.metrics) > 0
    assert isinstance(report.quality_gate_passed, bool)


@pytest.mark.asyncio
async def test_runner_agent_exception():
    class FailingAgent:
        async def run(self, query, **kw):
            raise RuntimeError("agent exploded")

    runner = EvaluationRunner(
        agent=FailingAgent(),
        evaluators=[TaskCompletionEvaluator()],
        thresholds=ThresholdConfig(),
    )
    report = await runner.run(_dataset().cases[:1])
    # Agent failure should produce failed case, not crash
    assert report.total_cases == 1
    assert report.passed_cases == 0
    assert not report.quality_gate_passed


@pytest.mark.asyncio
async def test_quality_gate_fails_on_low_metrics():
    """Quality gate must fail when thresholds aren't met."""
    agent = MockAgent(default_fail=True)
    runner = EvaluationRunner(
        agent=agent,
        evaluators=[TaskCompletionEvaluator()],
        thresholds=ThresholdConfig(min_pass_rate=0.9),
    )
    report = await runner.run(_dataset().cases)
    assert not report.quality_gate_passed


@pytest.mark.asyncio
async def test_report_serialization():
    agent = MockAgent()
    runner = EvaluationRunner(agent=agent, thresholds=ThresholdConfig())
    report = await runner.run(_dataset().cases[:1])

    d = report_to_dict(report)
    assert d["total_cases"] == 1
    assert "metrics" in d
    assert "case_results" in d

    js = report_to_json(report)
    assert '"run_id"' in js

    table = format_report_table(report)
    assert "Evaluation Report" in table
    assert "Quality gate" in table
