"""Report generator agent — synthesizes findings into a cited report."""
import re
from typing import Any, Dict, List, Optional

import structlog

from agents.base import AgentCapabilities, AgentResult, BaseAgent
from agents.llm_utils import messages
from memory.working import SourceRecord, WorkingMemory

logger = structlog.get_logger(__name__)

REPORT_SYSTEM = """You are a research report writer. Write a comprehensive,
well-structured answer to the research question using ONLY the provided
findings and sources.

Rules:
- Cite every factual claim with [n] matching the numbered sources.
- Structure: summary, key findings (with citations), analysis, conclusion.
- Note confidence level and any gaps/limitations at the end.
- Do NOT invent sources or claims not in the findings.
- Write in markdown."""


class ReportGenerator(BaseAgent):
    """Generates the final cited research report."""

    def __init__(
        self,
        config: Optional[Dict[str, Any]] = None,
        llm=None,
        loop=None,
        memory: Optional[WorkingMemory] = None,
    ):
        super().__init__(config)
        self._llm = llm
        self._loop = loop
        self.memory = memory or WorkingMemory()

    def _record_usage(self, model: str, usage) -> None:
        if self._loop is not None:
            self._loop.record_llm_usage(model, usage)

    def get_capabilities(self) -> AgentCapabilities:
        return AgentCapabilities(
            name="report_generator",
            description="Synthesizes findings into a cited markdown report",
            input_types=["dict"],
            output_types=["report"],
            max_retries=2,
            timeout_seconds=180,
        )

    def validate_input(self, input_data: Dict[str, Any]) -> bool:
        return bool(input_data.get("query"))

    def _get_llm(self):
        if self._llm is None:
            from providers.factory import get_llm
            self._llm = get_llm()
        return self._llm

    def _build_context(self, input_data: Dict[str, Any]) -> str:
        """Build numbered source + findings context for the LLM."""
        sources: List[SourceRecord] = input_data.get("sources") or self.memory.get_sources()
        findings: List[str] = input_data.get("findings") or self.memory.get_findings()

        # Number sources 1..N for citation markers
        src_lines = []
        id_to_num = {}
        for i, s in enumerate(sources, start=1):
            id_to_num[s.id] = i
            title = s.title or s.url
            src_lines.append(f"[{i}] {title} — {s.url}")

        # Rewrite finding source tags to numeric citations
        finding_lines = []
        for f in findings:
            # finding text may contain [src:ID]
            def repl(m):
                sid = m.group(1)
                return f"[{id_to_num.get(sid, '?')}]"
            cleaned = re.sub(r"\[src:([a-zA-Z0-9]+)\]", repl, f)
            finding_lines.append(f"- {cleaned}")

        observations = self.memory.observations_summary(max_items=10)
        return (
            f"SOURCES:\n" + "\n".join(src_lines) + "\n\n"
            f"FINDINGS:\n" + "\n".join(finding_lines) + "\n\n"
            f"RECENT OBSERVATIONS:\n{observations}"
        )

    async def execute(self, input_data: Dict[str, Any]) -> AgentResult:
        query = input_data["query"]
        llm = self._get_llm()
        context = self._build_context(input_data)

        user_prompt = (
            f"Research question: {query}\n\n{context}\n\n"
            "Write the research report now."
        )
        try:
            resp = await llm.chat_completion(
                messages=messages(REPORT_SYSTEM, user_prompt),
                temperature=0.4,
                max_tokens=4000,
            )
            self._record_usage(resp.model, resp.usage)
        except Exception as e:
            logger.error("report_llm_failed", error=str(e))
            return AgentResult(success=False, error=f"Report LLM failed: {e}")

        report_text = resp.content.strip()

        # Build citation list from memory sources actually referenced
        sources: List[SourceRecord] = (
            input_data.get("sources") or self.memory.get_sources()
        )
        citations = []
        for i, s in enumerate(sources, start=1):
            if f"[{i}]" in report_text or s.used_in_findings:
                citations.append({
                    "source_id": s.id,
                    "url": s.url,
                    "title": s.title,
                    "verified": True,
                })

        return AgentResult(
            success=True,
            data={
                "report": report_text,
                "citations": citations,
                "usage": resp.usage,
            },
            metadata={"model": resp.model},
        )
