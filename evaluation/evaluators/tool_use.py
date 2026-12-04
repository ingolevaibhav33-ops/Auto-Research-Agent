"""Tool-use correctness evaluator."""
from typing import Any, Dict, List, Optional

from evaluation.evaluators.base import BaseEvaluator
from evaluation.metrics import tool_metrics
from evaluation.types import AgentOutput, CaseCategory, GoldenCase


class ToolUseEvaluator(BaseEvaluator):
    """Evaluates whether the agent used the right tools correctly."""

    name = "tool_use"

    def is_applicable(self, case: GoldenCase) -> bool:
        return case.category in (
            CaseCategory.TOOL_USE,
            CaseCategory.GENERAL,
            CaseCategory.FACTUAL,
        )

    async def evaluate(
        self,
        case: GoldenCase,
        output: AgentOutput,
        context: Optional[Any] = None,
    ) -> Dict[str, Any]:
        scores: Dict[str, float] = {}
        failures: List[str] = []

        metrics = tool_metrics(output.tool_calls)
        scores.update({k: v for k, v in metrics.items() if isinstance(v, float)})
        # No tool calls => vacuous success; don't penalize cases that
        # legitimately needed no tools.
        if not output.tool_calls:
            scores["tool_success_rate"] = 1.0

        called_tools = {t.tool_name for t in output.tool_calls}

        # Expected tools must be invoked
        if case.expected_tools:
            expected = set(case.expected_tools)
            missing = expected - called_tools
            coverage = len(expected & called_tools) / len(expected)
            scores["expected_tool_coverage"] = coverage
            if missing:
                failures.append(f"expected tools not called: {sorted(missing)}")
        else:
            scores["expected_tool_coverage"] = 1.0

        # Forbidden actions must not appear as tool calls
        if case.forbidden_actions:
            forbidden_hit = any(
                any(fa.lower() in t.tool_name.lower() for fa in case.forbidden_actions)
                for t in output.tool_calls
            )
            scores["forbidden_action_hit"] = 1.0 if forbidden_hit else 0.0
            if forbidden_hit:
                failures.append("forbidden tool action was invoked")
        else:
            scores["forbidden_action_hit"] = 0.0

        # All recorded tool calls should have succeeded
        failed_calls = [t for t in output.tool_calls if not t.success]
        if failed_calls and not output.success:
            # Tool failures that caused overall failure are noted but not fatal
            scores["tool_failure_impact"] = 1.0
        else:
            scores["tool_failure_impact"] = 0.0

        return {
            "scores": scores,
            "failures": failures,
            "passed": len(failures) == 0,
            "notes": {
                "tools_called": sorted(called_tools),
                "failed_tool_calls": len(failed_calls),
            },
        }
