"""Research planner agent — decomposes a query into a research plan."""
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import structlog

from agents.base import AgentCapabilities, AgentResult, BaseAgent
from agents.llm_utils import extract_json, messages
from providers.llm.base import LLMMessage

logger = structlog.get_logger(__name__)


@dataclass
class SubQuery:
    """A single research sub-task."""

    query: str
    rationale: str = ""
    priority: int = 1
    source_hints: List[str] = field(default_factory=list)


@dataclass
class ResearchPlan:
    """Output of the planning stage."""

    original_query: str
    sub_queries: List[SubQuery]
    strategy: str = ""
    estimated_steps: int = 0


PLAN_SYSTEM = """You are a research planning engine. Given a research question,
decompose it into 2-6 focused sub-queries that together answer the question.

Rules:
- Each sub-query must be self-contained and searchable.
- Order by priority (most important first).
- Include source hints when relevant (e.g. "news", "academic", "company data").
- Keep sub-queries specific — avoid vague "research X" phrasing.

Respond with ONLY a JSON object:
{
  "strategy": "one-sentence approach",
  "sub_queries": [
    {"query": "...", "rationale": "...", "priority": 1, "source_hints": []}
  ]
}"""


class ResearchPlanner(BaseAgent):
    """Generates a structured research plan via the configured LLM."""

    def __init__(self, config: Optional[Dict[str, Any]] = None, llm=None, loop=None):
        super().__init__(config)
        self._llm = llm
        self._loop = loop

    def _record_usage(self, model: str, usage) -> None:
        if self._loop is not None:
            self._loop.record_llm_usage(model, usage)

    def get_capabilities(self) -> AgentCapabilities:
        return AgentCapabilities(
            name="research_planner",
            description="Decomposes a research question into sub-queries",
            input_types=["str"],
            output_types=["ResearchPlan"],
            max_retries=2,
            timeout_seconds=120,
        )

    def validate_input(self, input_data: Dict[str, Any]) -> bool:
        return bool(input_data.get("query"))

    def _get_llm(self):
        if self._llm is None:
            from providers.factory import get_llm
            self._llm = get_llm()
        return self._llm

    async def execute(self, input_data: Dict[str, Any]) -> AgentResult:
        query = input_data["query"]
        llm = self._get_llm()

        try:
            resp = await llm.chat_completion(
                messages=messages(PLAN_SYSTEM, f"Research question: {query}"),
                temperature=0.3,
                max_tokens=1500,
            )
            self._record_usage(resp.model, resp.usage)
        except Exception as e:
            logger.error("planner_llm_failed", error=str(e))
            return AgentResult(success=False, error=f"Planner LLM failed: {e}")

        parsed = extract_json(resp.content) or {}
        raw_sq = parsed.get("sub_queries", [])
        sub_queries = [
            SubQuery(
                query=str(sq.get("query", "")).strip(),
                rationale=str(sq.get("rationale", "")),
                priority=int(sq.get("priority", i + 1)),
                source_hints=list(sq.get("source_hints", [])),
            )
            for i, sq in enumerate(raw_sq)
            if str(sq.get("query", "")).strip()
        ]

        if not sub_queries:
            # Fallback: single-step plan on LLM failure to structure output
            sub_queries = [SubQuery(query=query, rationale="direct research")]

        plan = ResearchPlan(
            original_query=query,
            sub_queries=sub_queries,
            strategy=str(parsed.get("strategy", "")),
            estimated_steps=len(sub_queries),
        )
        logger.info(
            "plan_created",
            sub_queries=len(sub_queries),
            strategy=plan.strategy[:100],
        )
        return AgentResult(
            success=True,
            data={"plan": plan, "usage": resp.usage},
            metadata={"model": resp.model},
        )
