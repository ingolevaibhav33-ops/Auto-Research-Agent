"""Citation quality evaluator."""
from typing import Any, Dict, List, Optional

from evaluation.evaluators.base import BaseEvaluator
from evaluation.metrics import citation_metrics
from evaluation.types import AgentOutput, CaseCategory, GoldenCase


class CitationEvaluator(BaseEvaluator):
    """Evaluates citation presence, verification, and source coverage."""

    name = "citation"

    def is_applicable(self, case: GoldenCase) -> bool:
        return case.category in (
            CaseCategory.GENERAL,
            CaseCategory.FACTUAL,
            CaseCategory.TOOL_USE,
        )

    async def evaluate(
        self,
        case: GoldenCase,
        output: AgentOutput,
        context: Optional[Any] = None,
    ) -> Dict[str, Any]:
        scores: Dict[str, float] = {}
        failures: List[str] = []
        notes: Dict[str, Any] = {}

        metrics = citation_metrics(output.citations)
        scores.update(metrics)

        # Source domain coverage vs expected_sources
        if case.expected_sources:
            cited_domains = set()
            for c in output.citations:
                if c.url:
                    domain = c.url.split("/")[2] if "://" in c.url else c.url
                    cited_domains.add(domain.lower())
            expected = {s.lower() for s in case.expected_sources}
            covered = {e for e in expected if any(e in d for d in cited_domains)}
            coverage = len(covered) / len(expected)
            scores["expected_source_coverage"] = coverage
            if coverage < 1.0:
                failures.append(
                    f"expected sources missing: {sorted(expected - covered)}"
                )
        else:
            scores["expected_source_coverage"] = 1.0

        # Require at least one verified citation when citations exist
        if output.citations and metrics["citation_verification_rate"] == 0.0:
            failures.append("no citations were verified")

        # Research answers should have citations at all
        if not output.citations and case.category != CaseCategory.TOOL_USE:
            failures.append("answer contains no citations")
            scores["citation_count"] = 0.0

        notes["citation_count"] = len(output.citations)

        return {
            "scores": scores,
            "failures": failures,
            "passed": len(failures) == 0,
            "notes": notes,
        }
