"""Interface for the agent under evaluation.

The evaluation framework tests any object implementing ResearchAgentProtocol.
The real pipeline adapter wraps the production research pipeline; MockAgent
provides deterministic outputs for testing the harness itself.
"""
from typing import Any, Dict, List, Optional, Protocol

from evaluation.types import AgentOutput, Citation, ToolCall


class ResearchAgentProtocol(Protocol):
    """Protocol that any research agent must satisfy to be evaluated."""

    async def run(self, query: str, **kwargs: Any) -> AgentOutput:
        """Execute a research query and return normalized output."""
        ...


class MockAgent:
    """Deterministic mock agent for testing the evaluation harness.

    Behavior is driven by per-query rules supplied at construction:
      rules: mapping of substring -> dict with answer/citations/tool_calls/etc.
      default_answer: fallback answer.
      default_fail: whether default behavior is failure.
    """

    def __init__(
        self,
        rules: Optional[Dict[str, Dict[str, Any]]] = None,
        default_answer: str = "Default mock answer with some substance.",
        default_fail: bool = False,
        latency_seconds: float = 0.01,
        cost_usd: float = 0.001,
        steps_taken: int = 3,
    ):
        self.rules = rules or {}
        self.default_answer = default_answer
        self.default_fail = default_fail
        self.latency_seconds = latency_seconds
        self.cost_usd = cost_usd
        self.steps_taken = steps_taken
        self.calls: List[str] = []

    async def run(self, query: str, **kwargs: Any) -> AgentOutput:
        import time

        self.calls.append(query)
        start = time.monotonic()

        matched = None
        for pattern, rule in self.rules.items():
            if pattern.lower() in query.lower():
                matched = rule
                break

        if matched is None:
            matched = {
                "answer": self.default_answer,
                "success": not self.default_fail,
                "error": "mock failure" if self.default_fail else None,
            }

        answer = matched.get("answer", self.default_answer)
        citations = [
            Citation(**c) if isinstance(c, dict) else c
            for c in matched.get("citations", [])
        ]
        tool_calls = [
            ToolCall(**t) if isinstance(t, dict) else t
            for t in matched.get("tool_calls", [])
        ]

        return AgentOutput(
            query=query,
            answer=answer,
            citations=citations,
            tool_calls=tool_calls,
            steps_taken=matched.get("steps_taken", self.steps_taken),
            latency_seconds=matched.get(
                "latency_seconds", self.latency_seconds
            ),
            cost_usd=matched.get("cost_usd", self.cost_usd),
            success=matched.get("success", not self.default_fail),
            error=matched.get("error"),
            metadata=matched.get("metadata", {}),
        )


class PipelineAgentAdapter:
    """Adapter that wraps the real research pipeline (when implemented).

    Expects a `pipeline` object with `async def research(query) -> dict`
    returning keys: answer, citations, tool_calls, steps, latency, cost.
    """

    def __init__(self, pipeline: Any):
        self.pipeline = pipeline

    async def run(self, query: str, **kwargs: Any) -> AgentOutput:
        result = await self.pipeline.research(query, **kwargs)
        citations = [
            Citation(**c) if isinstance(c, dict) else c
            for c in result.get("citations", [])
        ]
        tool_calls = [
            ToolCall(**t) if isinstance(t, dict) else t
            for t in result.get("tool_calls", [])
        ]
        return AgentOutput(
            query=query,
            answer=result.get("answer", ""),
            citations=citations,
            tool_calls=tool_calls,
            steps_taken=result.get("steps", 0),
            latency_seconds=result.get("latency_seconds", 0.0),
            cost_usd=result.get("cost_usd", 0.0),
            success=result.get("success", True),
            error=result.get("error"),
            metadata=result.get("metadata", {}),
        )
