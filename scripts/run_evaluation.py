"""CLI entrypoint for running the evaluation suite.

Usage:
    python scripts/run_evaluation.py [--dataset PATH ...] [--output PATH]
        [--mock] [--max-cases N] [--baseline PATH]

Exit code is 0 when the quality gate passes, 1 otherwise.
"""
import argparse
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from evaluation.agent_interface import MockAgent  # noqa: E402
from evaluation.dataset import GoldenDataset  # noqa: E402
from evaluation.evaluators import RegressionEvaluator  # noqa: E402
from evaluation.report import format_report_table, save_report  # noqa: E402
from evaluation.runner import DEFAULT_EVALUATORS, EvaluationRunner  # noqa: E402
from evaluation.thresholds import ThresholdConfig  # noqa: E402

DEFAULT_DATASET_DIR = Path("tests/fixtures/golden_dataset")
DEFAULT_RULES = Path("tests/fixtures/mocks/mock_agent_rules.json")
DEFAULT_OUTPUT = Path("reports/evaluation_latest.json")


def _build_mock_agent() -> MockAgent:
    """Build a mock agent driven by fixture rules (harness self-test)."""
    rules = {}
    if DEFAULT_RULES.exists():
        rules = json.loads(DEFAULT_RULES.read_text(encoding="utf-8"))
    return MockAgent(
        rules=rules,
        default_answer="I researched this topic and found relevant information.",
    )


async def _main() -> int:
    parser = argparse.ArgumentParser(description="Run evaluation suite")
    parser.add_argument("--dataset", nargs="*", default=None,
                        help="Dataset JSON files")
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT))
    parser.add_argument("--mock", action="store_true",
                        help="Use MockAgent (default)")
    parser.add_argument("--max-cases", type=int, default=None)
    parser.add_argument("--baseline", default=None,
                        help="Baseline report JSON for regression checks")
    parser.add_argument("--min-pass-rate", type=float, default=None)
    args = parser.parse_args()

    paths = [Path(p) for p in args.dataset] if args.dataset else sorted(
        DEFAULT_DATASET_DIR.glob("*.json")
    )
    dataset = GoldenDataset.from_files(paths)
    cases = dataset.filter(max_cases=args.max_cases)

    agent = _build_mock_agent()

    evaluators = list(DEFAULT_EVALUATORS)
    if args.baseline:
        evaluators.append(RegressionEvaluator(baseline_path=args.baseline))

    thresholds = ThresholdConfig.from_env()
    if args.min_pass_rate is not None:
        thresholds.min_pass_rate = args.min_pass_rate

    runner = EvaluationRunner(agent=agent, evaluators=evaluators,
                              thresholds=thresholds)
    report = await runner.run(cases)

    print(format_report_table(report))
    save_report(report, args.output)
    print(f"\nReport saved to {args.output}")

    return 0 if report.quality_gate_passed else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(_main()))
