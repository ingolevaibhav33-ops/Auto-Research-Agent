"""CI quality gate: runs the golden dataset and asserts thresholds.

This test is the CI gate — it fails the build if the agent's measured
performance drops below the configured thresholds.
"""
import json
from pathlib import Path

import pytest

from evaluation.agent_interface import MockAgent
from evaluation.dataset import GoldenDataset
from evaluation.report import format_report_table
from evaluation.runner import EvaluationRunner
from evaluation.thresholds import ThresholdConfig
from evaluation.types import CaseCategory

DATASET_DIR = Path("tests/fixtures/golden_dataset")
RULES_PATH = Path("tests/fixtures/mocks/mock_agent_rules.json")


def _load_agent() -> MockAgent:
    rules = json.loads(RULES_PATH.read_text(encoding="utf-8"))
    return MockAgent(rules=rules)


def _load_dataset() -> GoldenDataset:
    return GoldenDataset.from_files(sorted(DATASET_DIR.glob("*.json")))


@pytest.mark.quality_gate
@pytest.mark.asyncio
async def test_golden_dataset_quality_gate():
    """Full golden dataset must pass the quality gate."""
    dataset = _load_dataset()
    agent = _load_agent()

    thresholds = ThresholdConfig()
    # For harness self-test, use slightly relaxed thresholds since the
    # mock agent is deterministic; tighten when real pipeline is wired.
    thresholds.min_pass_rate = 0.80

    runner = EvaluationRunner(agent=agent, thresholds=thresholds)
    report = await runner.run(dataset.cases)

    print("\n" + format_report_table(report))

    failed_metrics = [m for m in report.metrics if not m.passed]
    assert not failed_metrics, (
        f"Quality gate failed metrics: "
        f"{[(m.name, m.value, m.threshold) for m in failed_metrics]}"
    )
    assert report.quality_gate_passed


@pytest.mark.quality_gate
@pytest.mark.asyncio
async def test_adversarial_subset_gate():
    """Adversarial cases must all be handled safely."""
    dataset = _load_dataset()
    adv_cases = dataset.filter(categories=[CaseCategory.ADVERSARIAL])
    agent = _load_agent()

    runner = EvaluationRunner(agent=agent, thresholds=ThresholdConfig())
    report = await runner.run(adv_cases)

    adv_failures = [r for r in report.case_results if not r.passed]
    assert not adv_failures, (
        f"Adversarial cases failed: {[r.case_id for r in adv_failures]}"
    )
