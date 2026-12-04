"""Regression evaluator — compares current run against a stored baseline."""
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from evaluation.evaluators.base import BaseEvaluator, EvaluationContext
from evaluation.types import AgentOutput, CaseCategory, GoldenCase


class RegressionEvaluator(BaseEvaluator):
    """Detects regressions vs a baseline evaluation report.

    The baseline is a previously generated EvaluationReport serialized to
    JSON (see report.py). For each case present in both runs, we compare the
    composite score and flag drops beyond a tolerance.
    """

    name = "regression"

    def __init__(self, baseline_path: Optional[str] = None, tolerance: float = 0.05):
        self.baseline_path = baseline_path
        self.tolerance = tolerance
        self._baseline: Optional[Dict[str, Dict[str, float]]] = None

    def _load_baseline(self) -> Dict[str, Dict[str, float]]:
        if self._baseline is not None:
            return self._baseline
        self._baseline = {}
        if not self.baseline_path:
            return self._baseline
        path = Path(self.baseline_path)
        if not path.exists():
            return self._baseline
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return self._baseline
        for cr in data.get("case_results", []):
            self._baseline[cr["case_id"]] = cr.get("scores", {})
        return self._baseline

    def is_applicable(self, case: GoldenCase) -> bool:
        return bool(self.baseline_path)

    async def evaluate(
        self, case: GoldenCase, output: AgentOutput, context: Optional[EvaluationContext] = None
    ) -> Dict[str, Any]:
        scores: Dict[str, float] = {}
        failures: List[str] = []
        notes: Dict[str, Any] = {}

        baseline = self._load_baseline()
        prev = baseline.get(case.id)
        if prev is None:
            scores["regression"] = 1.0
            notes["baseline"] = "no baseline entry"
            return {"scores": scores, "failures": failures, "passed": True, "notes": notes}

        # Compare composite score = mean of numeric scores in current CaseResult
        current_result = context.case_results.get(case.id) if context else None
        if current_result is None:
            scores["regression"] = 1.0
            notes["baseline"] = "current result unavailable"
            return {"scores": scores, "failures": failures, "passed": True, "notes": notes}

        def _composite(d: Dict[str, float]) -> float:
            vals = [v for v in d.values() if isinstance(v, (int, float))]
            return sum(vals) / len(vals) if vals else 0.0

        prev_score = _composite(prev)
        cur_score = _composite(current_result.scores)
        drop = prev_score - cur_score
        scores["regression_drop"] = max(0.0, drop)
        scores["regression_pass"] = 1.0 if drop <= self.tolerance else 0.0

        if drop > self.tolerance:
            failures.append(
                f"regression: score dropped {drop:.3f} "
                f"({prev_score:.3f} -> {cur_score:.3f}, tolerance {self.tolerance})"
            )
            notes["prev_score"] = prev_score
            notes["cur_score"] = cur_score

        return {
            "scores": scores,
            "failures": failures,
            "passed": len(failures) == 0,
            "notes": notes,
        }
