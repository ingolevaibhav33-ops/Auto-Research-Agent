"""Base evaluator interface."""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from evaluation.types import AgentOutput, CaseResult, GoldenCase


@dataclass
class EvaluationContext:
    """Shared context passed to evaluators during a run."""

    outputs: Dict[str, AgentOutput] = field(default_factory=dict)
    case_results: Dict[str, CaseResult] = field(default_factory=dict)
    config: Dict[str, Any] = field(default_factory=dict)
    llm_judge: Optional[Any] = None


class BaseEvaluator(ABC):
    """Base class for per-case evaluators.

    Each evaluator inspects a GoldenCase + AgentOutput pair and returns
    a partial CaseResult with scores and pass/fail contribution.
    """

    name: str = "base"

    @abstractmethod
    async def evaluate(
        self,
        case: GoldenCase,
        output: AgentOutput,
        context: Optional[EvaluationContext] = None,
    ) -> Dict[str, Any]:
        """Evaluate one case.

        Returns a dict with keys:
            scores: Dict[str, float]
            failures: List[str]
            passed: bool (optional; runner combines results)
            notes: Dict[str, Any] (optional)
        """
        pass

    def is_applicable(self, case: GoldenCase) -> bool:
        """Whether this evaluator applies to the given case."""
        return True
