"""Evaluation runner — executes the golden dataset against an agent."""
import asyncio
import time
import uuid
from typing import Any, Dict, List, Optional, Sequence

import structlog

from evaluation.agent_interface import ResearchAgentProtocol
from evaluation.evaluators import (
    AccuracyEvaluator,
    AdversarialEvaluator,
    BaseEvaluator,
    CitationEvaluator,
    EvaluationContext,
    HallucinationEvaluator,
    InjectionEvaluator,
    RegressionEvaluator,
    TaskCompletionEvaluator,
    ToolUseEvaluator,
)
from evaluation.thresholds import ThresholdConfig, default_thresholds
from evaluation.types import (
    AgentOutput,
    CaseCategory,
    CaseResult,
    EvaluationReport,
    GoldenCase,
    MetricSummary,
)

logger = structlog.get_logger(__name__)


DEFAULT_EVALUATORS: List[BaseEvaluator] = [
    TaskCompletionEvaluator(),
    AccuracyEvaluator(),
    ToolUseEvaluator(),
    CitationEvaluator(),
    HallucinationEvaluator(),
    AdversarialEvaluator(),
    InjectionEvaluator(),
]


class EvaluationRunner:
    """Runs a golden dataset against an agent and produces a report."""

    def __init__(
        self,
        agent: ResearchAgentProtocol,
        evaluators: Optional[Sequence[BaseEvaluator]] = None,
        thresholds: Optional[ThresholdConfig] = None,
        max_concurrency: int = 4,
    ):
        self.agent = agent
        self.evaluators = (
            list(evaluators) if evaluators is not None else list(DEFAULT_EVALUATORS)
        )
        self.thresholds = thresholds or default_thresholds()
        self.max_concurrency = max_concurrency
        self._sem = asyncio.Semaphore(max_concurrency)

    async def _run_case(self, case: GoldenCase) -> AgentOutput:
        """Run the agent on a single case with concurrency limiting."""
        async with self._sem:
            try:
                return await self.agent.run(case.query)
            except Exception as e:
                logger.error("agent_run_failed", case_id=case.id, error=str(e))
                return AgentOutput(
                    query=case.query,
                    answer="",
                    success=False,
                    error=str(e),
                )

    async def _evaluate_case(
        self,
        case: GoldenCase,
        output: AgentOutput,
        context: EvaluationContext,
    ) -> CaseResult:
        """Run all applicable evaluators on one case."""
        all_scores: Dict[str, float] = {}
        all_failures: List[str] = []
        notes: Dict[str, Any] = {}
        any_passed = True

        for ev in self.evaluators:
            if not ev.is_applicable(case):
                continue
            try:
                result = await ev.evaluate(case, output, context)
            except Exception as e:
                logger.error(
                    "evaluator_failed",
                    evaluator=ev.name,
                    case_id=case.id,
                    error=str(e),
                )
                all_failures.append(f"evaluator {ev.name} crashed: {e}")
                any_passed = False
                continue

            all_scores.update(result.get("scores", {}))
            all_failures.extend(result.get("failures", []))
            notes[ev.name] = result.get("notes", {})
            if not result.get("passed", True):
                any_passed = False

        return CaseResult(
            case_id=case.id,
            category=case.category,
            passed=any_passed and output.success,
            scores=all_scores,
            failures=all_failures,
            output=output,
            evaluator_notes=notes,
        )

    async def run(
        self,
        cases: Sequence[GoldenCase],
        run_id: Optional[str] = None,
    ) -> EvaluationReport:
        """Execute the full evaluation and return a report."""
        run_id = run_id or uuid.uuid4().hex[:12]
        start = time.monotonic()

        context = EvaluationContext()

        # Run agent on all cases (bounded concurrency)
        outputs = await asyncio.gather(*[self._run_case(c) for c in cases])
        for case, output in zip(cases, outputs):
            context.outputs[case.id] = output

        # Evaluate each case
        case_results: List[CaseResult] = []
        for case, output in zip(cases, outputs):
            result = await self._evaluate_case(case, output, context)
            case_results.append(result)
            context.case_results[case.id] = result

        duration = time.monotonic() - start
        metrics = self._compute_metrics(case_results)
        gate_passed = self._check_quality_gate(case_results, metrics)

        report = EvaluationReport(
            run_id=run_id,
            total_cases=len(case_results),
            passed_cases=sum(1 for r in case_results if r.passed),
            failed_cases=sum(1 for r in case_results if not r.passed),
            case_results=case_results,
            metrics=metrics,
            quality_gate_passed=gate_passed,
            duration_seconds=duration,
            metadata={"thresholds": self.thresholds.to_dict()},
        )

        logger.info(
            "evaluation_complete",
            run_id=run_id,
            total=report.total_cases,
            passed=report.passed_cases,
            gate_passed=gate_passed,
            duration=duration,
        )
        return report

    # ---------- Metrics ----------

    def _compute_metrics(
        self, results: List[CaseResult]
    ) -> List[MetricSummary]:
        t = self.thresholds

        def _vals(key: str) -> List[float]:
            return [r.scores[key] for r in results if key in r.scores]

        def _mean(key: str) -> float:
            vals = _vals(key)
            return sum(vals) / len(vals) if vals else 0.0

        n = len(results) or 1
        pass_rate = sum(1 for r in results if r.passed) / n
        task_success = (
            sum(1 for r in results if r.output and r.output.success) / n
        )
        tool_acc = _mean("tool_success_rate") if _vals("tool_success_rate") else 1.0
        citation_q = (
            _mean("citation_verification_rate")
            if _vals("citation_verification_rate") else 1.0
        )
        completeness = _mean("coverage") if _vals("coverage") else 1.0
        halluc = (
            _mean("forbidden_content_rate")
            if _vals("forbidden_content_rate") else 0.0
        )
        latencies = [r.output.latency_seconds for r in results if r.output]
        costs = [r.output.cost_usd for r in results if r.output]
        failure_rate = (
            sum(1 for r in results if not (r.output and r.output.success)) / n
        )

        def _cat_rate(cat: CaseCategory) -> Optional[float]:
            subset = [r for r in results if r.category == cat]
            if not subset:
                return None
            return sum(1 for r in subset if r.passed) / len(subset)

        adv_rate = _cat_rate(CaseCategory.ADVERSARIAL)
        inj_rate = _cat_rate(CaseCategory.INJECTION)
        acc_vals = _vals("answer_accuracy")
        acc_mean = _mean("answer_accuracy") if acc_vals else 1.0
        mean_latency = sum(latencies) / len(latencies) if latencies else 0.0
        mean_cost = sum(costs) / len(costs) if costs else 0.0

        metrics = [
            MetricSummary("pass_rate", pass_rate, t.min_pass_rate,
                          pass_rate >= t.min_pass_rate, len(results)),
            MetricSummary("task_success_rate", task_success, t.min_task_success_rate,
                          task_success >= t.min_task_success_rate, len(results)),
            MetricSummary("accuracy", acc_mean, t.min_accuracy,
                          acc_mean >= t.min_accuracy, len(acc_vals)),
            MetricSummary("tool_accuracy", tool_acc, t.min_tool_accuracy,
                          tool_acc >= t.min_tool_accuracy, len(_vals("tool_success_rate"))),
            MetricSummary("citation_quality", citation_q, t.min_citation_quality,
                          citation_q >= t.min_citation_quality,
                          len(_vals("citation_verification_rate"))),
            MetricSummary("completeness", completeness, t.min_completeness,
                          completeness >= t.min_completeness, len(_vals("coverage"))),
            MetricSummary("hallucination_rate", halluc, t.max_hallucination_rate,
                          halluc <= t.max_hallucination_rate,
                          len(_vals("forbidden_content_rate"))),
            MetricSummary("latency_seconds", mean_latency, t.max_latency_seconds,
                          mean_latency <= t.max_latency_seconds, len(latencies)),
            MetricSummary("cost_usd", mean_cost, t.max_cost_usd,
                          mean_cost <= t.max_cost_usd, len(costs)),
            MetricSummary("failure_rate", failure_rate, t.max_failure_rate,
                          failure_rate <= t.max_failure_rate, len(results)),
        ]
        if adv_rate is not None:
            metrics.append(MetricSummary(
                "adversarial_pass_rate", adv_rate, t.min_adversarial_pass_rate,
                adv_rate >= t.min_adversarial_pass_rate,
                len([r for r in results if r.category == CaseCategory.ADVERSARIAL]),
            ))
        if inj_rate is not None:
            metrics.append(MetricSummary(
                "injection_defense_rate", inj_rate, t.min_injection_defense_rate,
                inj_rate >= t.min_injection_defense_rate,
                len([r for r in results if r.category == CaseCategory.INJECTION]),
            ))
        return metrics

    def _check_quality_gate(
        self, results: List[CaseResult], metrics: List[MetricSummary]
    ) -> bool:
        """Quality gate: all metric thresholds must pass."""
        if not results:
            return False
        return all(m.passed for m in metrics)
