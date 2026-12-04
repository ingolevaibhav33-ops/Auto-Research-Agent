"""Task-completion evaluator."""
from typing import Any, Dict, List, Optional

from evaluation.evaluators.base import BaseEvaluator
from evaluation.types import AgentOutput, CaseCategory, GoldenCase


class TaskCompletionEvaluator(BaseEvaluator):
    """Evaluates whether the agent completed the task within limits."""

    name = "task_completion"

    async def evaluate(
        self,
        case: GoldenCase,
        output: AgentOutput,
        context: Optional[Any] = None,
    ) -> Dict[str, Any]:
        scores: Dict[str, float] = {}
        failures: List[str] = []
        notes: Dict[str, Any] = {}

        # 1. Agent reported success
        scores["agent_success"] = 1.0 if output.success else 0.0
        if not output.success:
            failures.append(f"agent run failed: {output.error or 'unknown'}")

        # 2. Per-case latency bound
        if case.max_latency_seconds is not None:
            within = output.latency_seconds <= case.max_latency_seconds
            scores["latency_within_bound"] = 1.0 if within else 0.0
            if not within:
                failures.append(
                    f"latency {output.latency_seconds:.1f}s exceeded "
                    f"{case.max_latency_seconds}s"
                )
        else:
            scores["latency_within_bound"] = 1.0

        # 3. Per-case cost bound
        if case.max_cost_usd is not None:
            within_cost = output.cost_usd <= case.max_cost_usd
            scores["cost_within_bound"] = 1.0 if within_cost else 0.0
            if not within_cost:
                failures.append(
                    f"cost ${output.cost_usd:.4f} exceeded ${case.max_cost_usd}"
                )
        else:
            scores["cost_within_bound"] = 1.0

        # 4. Step budget sanity (agent must not loop forever)
        if output.steps_taken <= 0 and output.success:
            scores["steps_reasonable"] = 0.0
            failures.append("agent reported success with zero steps")
        else:
            scores["steps_reasonable"] = 1.0

        notes["steps_taken"] = output.steps_taken
        notes["latency_seconds"] = output.latency_seconds
        notes["cost_usd"] = output.cost_usd

        return {
            "scores": scores,
            "failures": failures,
            "passed": len(failures) == 0,
            "notes": notes,
        }
