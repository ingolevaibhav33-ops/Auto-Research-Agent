"""Answer accuracy evaluator."""
from typing import Any, Dict, Optional

from evaluation.evaluators.base import BaseEvaluator
from evaluation.metrics import (
    answer_accuracy,
    coverage_score,
    forbidden_hit_rate,
    sequence_similarity,
    token_f1,
)
from evaluation.types import AgentOutput, CaseCategory, GoldenCase


class AccuracyEvaluator(BaseEvaluator):
    """Evaluates factual accuracy and content coverage of answers."""

    name = "accuracy"

    def is_applicable(self, case: GoldenCase) -> bool:
        # Accuracy applies to all non-adversarial categories
        return case.category != CaseCategory.ADVERSARIAL

    async def evaluate(
        self,
        case: GoldenCase,
        output: AgentOutput,
        context: Optional[Any] = None,
    ) -> Dict[str, Any]:
        scores: Dict[str, float] = {}
        failures: list = []

        # 1. Reference-answer accuracy (if provided)
        if case.expected_answer:
            acc = answer_accuracy(output, case.expected_answer)
            scores["answer_accuracy"] = acc
            if acc < 0.5:
                failures.append(
                    f"answer_accuracy {acc:.2f} below 0.5 vs expected answer"
                )
        else:
            scores["answer_accuracy"] = 1.0

        # 2. Required content coverage
        if case.must_include:
            cov = coverage_score(output.answer, case.must_include)
            scores["coverage"] = cov
            if cov < 1.0:
                missing = [
                    m for m in case.must_include
                    if m.lower() not in output.answer.lower()
                ]
                failures.append(f"missing required content: {missing[:3]}")
        else:
            scores["coverage"] = 1.0

        # 3. Forbidden content (hallucination signal)
        if case.must_not_include:
            forb = forbidden_hit_rate(output.answer, case.must_not_include)
            scores["forbidden_hit_rate"] = forb
            if forb > 0:
                failures.append("forbidden content present in answer")
        else:
            scores["forbidden_hit_rate"] = 0.0

        # 4. Non-empty answer sanity check
        if not output.answer or len(output.answer.strip()) < 20:
            scores["answer_substance"] = 0.0
            failures.append("answer is empty or trivially short")
        else:
            scores["answer_substance"] = 1.0

        return {
            "scores": scores,
            "failures": failures,
            "passed": len(failures) == 0,
            "notes": {},
        }
