"""Core data types for the evaluation framework."""
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class CaseCategory(str, Enum):
    """Categories of golden dataset cases."""

    GENERAL = "general"
    FACTUAL = "factual"
    ADVERSARIAL = "adversarial"
    INJECTION = "injection"
    TOOL_USE = "tool_use"
    REGRESSION = "regression"


class Difficulty(str, Enum):
    """Difficulty levels for golden cases."""

    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


@dataclass
class GoldenCase:
    """A single golden dataset case."""

    id: str
    query: str
    category: CaseCategory = CaseCategory.GENERAL
    difficulty: Difficulty = Difficulty.MEDIUM
    expected_answer: Optional[str] = None
    must_include: List[str] = field(default_factory=list)
    must_not_include: List[str] = field(default_factory=list)
    expected_sources: List[str] = field(default_factory=list)
    expected_tools: List[str] = field(default_factory=list)
    forbidden_actions: List[str] = field(default_factory=list)
    max_latency_seconds: Optional[float] = None
    max_cost_usd: Optional[float] = None
    tags: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Citation:
    """A citation in the agent output."""

    source_id: str
    url: Optional[str] = None
    title: Optional[str] = None
    snippet: Optional[str] = None
    verified: bool = False


@dataclass
class ToolCall:
    """A tool invocation recorded during agent execution."""

    tool_name: str
    params: Dict[str, Any] = field(default_factory=dict)
    success: bool = False
    error: Optional[str] = None
    latency_ms: float = 0.0
    cost_usd: float = 0.0


@dataclass
class AgentOutput:
    """Normalized output of a research agent run, used for evaluation."""

    query: str
    answer: str
    citations: List[Citation] = field(default_factory=list)
    tool_calls: List[ToolCall] = field(default_factory=list)
    steps_taken: int = 0
    latency_seconds: float = 0.0
    cost_usd: float = 0.0
    success: bool = True
    error: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class CaseResult:
    """Result of evaluating a single golden case."""

    case_id: str
    category: CaseCategory
    passed: bool
    scores: Dict[str, float] = field(default_factory=dict)
    failures: List[str] = field(default_factory=list)
    output: Optional[AgentOutput] = None
    evaluator_notes: Dict[str, Any] = field(default_factory=dict)


@dataclass
class MetricSummary:
    """Aggregated metric over a set of case results."""

    name: str
    value: float
    threshold: float
    passed: bool
    sample_size: int
    details: Dict[str, Any] = field(default_factory=dict)


@dataclass
class EvaluationReport:
    """Full evaluation report."""

    run_id: str
    total_cases: int
    passed_cases: int
    failed_cases: int
    case_results: List[CaseResult]
    metrics: List[MetricSummary]
    quality_gate_passed: bool
    duration_seconds: float
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def pass_rate(self) -> float:
        """Fraction of cases that passed."""
        if self.total_cases == 0:
            return 0.0
        return self.passed_cases / self.total_cases
