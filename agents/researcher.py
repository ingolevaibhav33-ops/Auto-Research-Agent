"""Researcher agent — executes a single sub-query end to end.

For each sub-query it:
  1. Runs web_search
  2. Reads the top N result pages via url_reader
  3. Asks the LLM to extract findings attributed to sources
  4. Records observations + findings in working memory
"""
from typing import Any, Dict, List, Optional

import structlog

from agents.base import AgentCapabilities, AgentResult, BaseAgent
from agents.llm_utils import extract_json, messages
from memory.working import Observation, WorkingMemory
from tools.base import ToolResult
from tools.registry import ToolRegistry

logger = structlog.get_logger(__name__)

EXTRACT_SYSTEM = """You are a research analyst. Given search results and page
content, extract concrete findings relevant to the research question.

Rules:
- Each finding must be a factual statement, one sentence.
- Tag each finding with the source number [n] matching the provided sources.
- Skip speculation; only report what the sources state.
- If sources conflict, note both.

Respond with ONLY JSON:
{"findings": [{"text": "...", "source": 1, "confidence": 0.8}]}"""


class ResearchStepExecutor(BaseAgent):
    """Executes one research sub-query using the tool registry."""

    def __init__(
        self,
        config: Optional[Dict[str, Any]] = None,
        llm=None,
        loop=None,
        tools: Optional[ToolRegistry] = None,
        memory: Optional[WorkingMemory] = None,
    ):
        super().__init__(config)
        self._llm = llm
        self._loop = loop
        self.tools = tools
        self.memory = memory or WorkingMemory()

    def _record_usage(self, model: str, usage) -> None:
        if self._loop is not None:
            self._loop.record_llm_usage(model, usage)

    def get_capabilities(self) -> AgentCapabilities:
        return AgentCapabilities(
            name="research_step_executor",
            description="Executes a research sub-query via search+read+extract",
            input_types=["dict"],
            output_types=["findings"],
            max_retries=2,
            timeout_seconds=300,
        )

    def validate_input(self, input_data: Dict[str, Any]) -> bool:
        return bool(input_data.get("query"))

    def _get_llm(self):
        if self._llm is None:
            from providers.factory import get_llm
            self._llm = get_llm()
        return self._llm

    async def _call_tool(self, name: str, params: Dict[str, Any]) -> ToolResult:
        # Route through the agentic loop when available so budgets,
        # approvals, retries, and observation logging are enforced.
        if self._loop is not None:
            return await self._loop.run_tool(name, params)
        if self.tools is None:
            from tools.registry import default_registry
            self.tools = default_registry()
        tool = self.tools.get(name)
        if tool is None:
            return ToolResult(
                success=False, error=f"tool '{name}' not registered",
            )
        return await tool.execute_with_retry(params)

    async def execute(self, input_data: Dict[str, Any]) -> AgentResult:
        query = input_data["query"]
        parent_query = input_data.get("parent_query", query)
        max_results = int(input_data.get("max_results", 5))
        read_top = int(input_data.get("read_top", 3))
        llm = self._get_llm()

        # 1. Search
        search_res = await self._call_tool(
            "web_search", {"query": query, "max_results": max_results}
        )
        self.memory.add_observation(Observation(
            kind="tool_call", content=f"web_search({query!r})",
            metadata={"success": search_res.success},
        ))
        if not search_res.success:
            return AgentResult(
                success=False,
                error=f"search failed: {search_res.error}",
                metadata={"stage": "search"},
            )

        results = (search_res.data or {}).get("results", [])
        if not results:
            return AgentResult(
                success=True,
                data={"findings": [], "sources": [], "note": "no results"},
            )

        # Register sources in memory
        source_records = []
        for r in results:
            rec = self.memory.add_source(
                url=r["url"], title=r.get("title"), snippet=r.get("snippet", "")
            )
            source_records.append({**r, "source_id": rec.id})

        # 2. Read top pages
        pages = []
        for r in source_records[:read_top]:
            read_res = await self._call_tool(
                "url_reader", {"url": r["url"], "max_chars": 8000}
            )
            self.memory.add_observation(Observation(
                kind="tool_call",
                content=f"url_reader({r['url'][:80]})",
                source_url=r["url"],
                metadata={"success": read_res.success},
            ))
            if read_res.success and read_res.data:
                pages.append({
                    "source_id": r["source_id"],
                    "url": r["url"],
                    "title": read_res.data.get("title", r.get("title", "")),
                    "text": read_res.data.get("text", "")[:6000],
                })

        if not pages:
            # Fall back to snippets only
            pages = [
                {
                    "source_id": r["source_id"],
                    "url": r["url"],
                    "title": r.get("title", ""),
                    "text": r.get("snippet", ""),
                }
                for r in source_records[:read_top]
            ]

        # 3. Extract findings via LLM
        sources_block = "\n\n".join(
            f"[Source {i + 1}] {p['title']} ({p['url']})\n{p['text'][:4000]}"
            for i, p in enumerate(pages)
        )
        user_prompt = (
            f"Research question: {parent_query}\n\n"
            f"Sub-query: {query}\n\n"
            f"Sources:\n{sources_block}"
        )
        try:
            resp = await llm.chat_completion(
                messages=messages(EXTRACT_SYSTEM, user_prompt),
                temperature=0.2,
                max_tokens=2000,
            )
            self._record_usage(resp.model, resp.usage)
        except Exception as e:
            logger.error("extract_llm_failed", error=str(e))
            return AgentResult(success=False, error=f"Extraction LLM failed: {e}")

        parsed = extract_json(resp.content) or {}
        raw_findings = parsed.get("findings", [])

        findings_out = []
        for f in raw_findings:
            text = str(f.get("text", "")).strip()
            if not text:
                continue
            src_idx = int(f.get("source", 1)) - 1
            src = pages[src_idx] if 0 <= src_idx < len(pages) else pages[0]
            finding_text = f"{text} [src:{src['source_id']}]"
            self.memory.add_finding(finding_text, source_id=src["source_id"])
            findings_out.append({
                "text": text,
                "source_id": src["source_id"],
                "url": src["url"],
                "confidence": float(f.get("confidence", 0.7)),
            })

        self.memory.add_observation(Observation(
            kind="findings",
            content=f"Extracted {len(findings_out)} findings for: {query}",
            step=query,
        ))

        return AgentResult(
            success=True,
            data={
                "findings": findings_out,
                "sources": [
                    {"source_id": p["source_id"], "url": p["url"],
                     "title": p["title"]}
                    for p in pages
                ],
                "usage": resp.usage,
            },
            metadata={"model": resp.model},
        )
