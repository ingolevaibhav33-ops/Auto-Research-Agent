"""Tests for quality gate thresholds and CI behavior."""
import pytest

from evaluation.thresholds import ThresholdConfig, default_thresholds
from evaluation.runner import EvaluationRunner
from evaluation.agent_interface import MockAgent
from evaluation.dataset import GoldenDataset
from evaluation.evaluators import TaskCompletionEvaluator
from evaluation.types import MetricSummary


def test_default_thresholds_reasonable():
    t = ThresholdConfig()
    assert 0 < t.min_pass_rate <= 1
    assert 0 < t.min_accuracy <= 1
    assert t.max_cost_usd > 0
    assert t.max_latency_seconds > 0


def test_threshold_env_override(monkeypatch):
    monkeypatch.setenv("EVAL_THRESHOLD_MIN_PASS_RATE", "0.5")
    monkeypatch.setenv("EVAL_THRESHOLD_MAX_COST_USD", "0.5")
    t = ThresholdConfig.from_env()
    assert t.min_pass_rate == 0.5
    assert t.max_cost_usd == 0.5


@pytest.mark.asyncio
async def test_gate_blocks_when_metric_fails():
    agent = MockAgent(latency_seconds=9999.0)
    ds = GoldenDataset.from_dicts([{"id": "a", "query": "slow query"}])
    runner = EvaluationRunner(
        agent=agent,
        evaluators=[TaskCompletionEvaluator()],
        thresholds=ThresholdConfig(
            min_pass_rate=0.0,
            max_latency_seconds=1.0,
        ),
    )
    report = await runner.run(ds.cases)
    # latency metric should fail -> gate fails even though case may pass
    latency_metric = next(m for m in report.metrics if m.name == "latency_seconds")
    assert not latency_metric.passed
    assert not report.quality_gate_passed
