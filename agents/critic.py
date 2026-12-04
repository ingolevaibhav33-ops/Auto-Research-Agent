"""Critic agent — reviews findings for gaps and suggests follow-ups."""
from typing import Any, Dict, List, Optional

import structlog

from agents.base import AgentCapabilities, AgentResult, BaseAgent
from agents.llm_utils import extract_json, messages

logger = structlog.get_logger(__name__)

CRITIC_SYSTEM = """You are a research critic. Review the findings against the
original research question.

Identify:
- coverage gaps (important aspects not addressed)
- weakly-supported claims
- contradictions
- missing perspectives (e.g. only pro views, no cons)

Decide if follow-up research is needed.

Respond with ONLY JSON:
{
  "confidence": 0.0-1.0,
  "gaps": ["..."],
  "follow_up_queries": ["..."],
  "needs_more_research": true/false
}
Set needs_more_research=true only if gaps are material."""


class CriticAgent(BaseAgent):
    """Evaluates research completeness and proposes follow-up queries."""

    def __init__(self, config: Optional[Dict[str, Any]] = None, llm=None, loop=None):
        super().__init__(config)
        self._llm = llm
        self._loop = loop

    def _record_usage(self, model: str, usage) -> None:
        if self._loop is not None:
            self._loop.record_llm_usage(model, usage)

    def get_capabilities(self) -> AgentCapabilities:
        return AgentCapabilities(
            name="research_critic",
            description="Reviews findings for gaps and suggests follow-ups",
            input_types=["dict"],
            output_types=["critique"],
            max_retries=1,
            timeout_seconds=120,
        )

    def validate_input(self, input_data: Dict[str, Any]) -> bool:
        return bool(input_data.get("query")) and bool(
            input_data.get("findings_summary")
        )

    def _get_llm(self):
        if self._llm is None:
            from providers.factory import get_llm
            self._llm = get_llm()
        return self._llm

    async def execute(self, input_data: Dict[str, Any]) -> AgentResult:
        query = input_data["query"]
        findings_summary = input_data["findings_summary"]
        llm = self._get_llm()

        user_prompt = (
            f"Original research question: {query}\n\n"
            f"Findings collected so far:\n{findings_summary}"
        )
        try:
            resp = await llm.chat_completion(
                messages=messages(CRITIC_SYSTEM, user_prompt),
                temperature=0.2,
                max_tokens=1200,
            )
            self._record_usage(resp.model, resp.usage)
        except Exception as e:
            logger.error("critic_llm_failed", error=str(e))
            # Non-fatal: treat as no critique needed
            return AgentResult(
                success=True,
                data={
                    "critique": {
                        "confidence": 0.5,
                        "gaps": [],
                        "follow_up_queries": [],
                        "needs_more_research": False,
                    },
                    "degraded": True,
                },
            )

        parsed = extract_json(resp.content) or {}
        result = {
            "confidence": float(parsed.get("confidence", 0.5)),
            "gaps": list(parsed.get("gaps", [])),
            "follow_up_queries": [
                str(q) for q in parsed.get("follow_up_queries", [])
            ],
            "needs_more_research": bool(parsed.get("needs_more_research", False)),
        }
        logger.info(
            "critique_done",
            confidence=result["confidence"],
            gaps=len(result["gaps"]),
            follow_ups=len(result["follow_up_queries"]),
        )
        return AgentResult(
            success=True,
            data={"critique": result, "usage": resp.usage},
            metadata={"model": resp.model},
        )
