"""DeepResearchPipeline — autonomous multi-step research orchestrator.

Implements the ResearchAgentProtocol used by the evaluation framework.

Flow:
    query -> state machine -> planner -> researcher (per sub-query)
        -> critic (gap analysis + optional follow-up round)
        -> synthesize (store findings in vector store)
        -> reporter -> AgentOutput

All stages run under an AgenticLoop enforcing MAX_STEPS, MAX_COST,
TIMEOUT, and RETRY_LIMIT. State is tracked via ResearchSessionState.
"""
import time
import uuid
from typing import Any, Awaitable, Callable, Dict, List, Optional

import structlog

from agents.critic import CriticAgent
from agents.planner import ResearchPlanner, SubQuery
from agents.reporter import ReportGenerator
from agents.researcher import ResearchStepExecutor
from evaluation.types import AgentOutput, Citation, ToolCall
from memory.working import WorkingMemory
from orchestration.loop import AgenticLoop, BudgetExceeded, LoopLimits
from state_machine.states import (
    InvalidTransition,
    ResearchSessionState,
    SessionState,
)
from tools.registry import ToolRegistry, default_registry

logger = structlog.get_logger(__name__)

ApprovalCallback = Callable[[str, Dict[str, Any]], Awaitable[bool]]


class DeepResearchPipeline:
    """Autonomous deep-research pipeline."""

    def __init__(
        self,
        llm=None,
        tools: Optional[ToolRegistry] = None,
        limits: Optional[LoopLimits] = None,
        approval_callback: Optional[ApprovalCallback] = None,
        human_approval_enabled: bool = False,
        max_critique_rounds: int = 1,
        max_findings_store: int = 30,
    ):
        self._llm = llm
        self._tools = tools
        self.limits = limits or LoopLimits()
        self.approval_callback = approval_callback
        self.human_approval_enabled = human_approval_enabled
        self.max_critique_rounds = max_critique_rounds
        self.max_findings_store = max_findings_store
        self._last_report: Optional[Dict[str, Any]] = None

    def _get_llm(self):
        if self._llm is None:
            from providers.factory import get_llm
            self._llm = get_llm()
        return self._llm

    # ---------- stage helpers ----------

    async def _research_subquery(
        self,
        executor: ResearchStepExecutor,
        loop: AgenticLoop,
        sub: SubQuery,
        parent_query: str,
    ) -> Dict[str, Any]:
        """Run one sub-query; returns aggregated data or raises."""
        result = await executor.execute_with_retry({
            "query": sub.query,
            "parent_query": parent_query,
            "max_results": 5,
            "read_top": 3,
        })
        if result.metadata and result.metadata.get("model"):
            loop.record_llm_usage(
                result.metadata["model"],
                (result.data or {}).get("usage"),
            )
        if not result.success:
            logger.warning(
                "subquery_failed", query=sub.query[:80], error=result.error
            )
            return {"findings": [], "sources": [], "failed": True,
                    "error": result.error}
        return result.data or {}

    async def _store_findings(
        self, loop: AgenticLoop, memory: WorkingMemory
    ) -> None:
        """Persist findings into the vector store for retrieval/RAG."""
        findings = memory.get_findings()[: self.max_findings_store]
        for f in findings:
            try:
                clean = f.split("[src:")[0].strip()
                await loop.run_tool(
                    "knowledge_store",
                    {
                        "action": "store",
                        "text": clean[:2000],
                        "metadata": {"type": "finding"},
                    },
                    step_label="synthesize",
                )
            except BudgetExceeded:
                raise
            except Exception as e:
                logger.warning("finding_store_failed", error=str(e))

    def _tool_calls(self, loop: AgenticLoop) -> List[ToolCall]:
        return [
            ToolCall(
                tool_name=t["tool"],
                success=t["success"],
                error=t.get("error"),
                latency_ms=t.get("latency_ms", 0.0),
                cost_usd=t.get("cost_usd", 0.0),
            )
            for t in loop.tool_log
        ]

    def _partial_output(
        self, query, loop, memory, all_findings, all_sources,
        start, termination_reason, termination_detail, error=None,
    ) -> AgentOutput:
        latency = time.monotonic() - start
        partial = "\n\n".join(
            (f["text"] if isinstance(f, dict) else str(f))
            for f in all_findings[:20]
        )
        return AgentOutput(
            query=query,
            answer=partial
            or f"Research incomplete: {termination_detail or error or ''}",
            citations=[
                Citation(
                    source_id=s.get("source_id", ""),
                    url=s.get("url"),
                    title=s.get("title"),
                    verified=True,
                )
                for s in all_sources[:20]
            ],
            tool_calls=self._tool_calls(loop),
            steps_taken=loop.steps_taken,
            latency_seconds=round(latency, 3),
            cost_usd=round(loop.cost_usd, 6),
            success=False,
            error=error or termination_detail or termination_reason,
            metadata={
                "termination": termination_reason,
                "partial": True,
            },
        )

    # ---------- main entry ----------

    async def run(self, query: str, **kwargs: Any) -> AgentOutput:
        """Execute a full autonomous research run."""
        start = time.monotonic()
        session_id = uuid.uuid4().hex[:12]
        state = ResearchSessionState(session_id, query)
        memory = WorkingMemory()
        registry = self._tools or default_registry()
        loop = AgenticLoop(
            registry=registry,
            memory=memory,
            limits=self.limits,
            approval_callback=self.approval_callback,
            human_approval_enabled=self.human_approval_enabled,
        )
        llm = self._get_llm()

        all_findings: List[Dict[str, Any]] = []
        all_sources: List[Dict[str, Any]] = []
        termination_reason = "completed"
        termination_detail = ""
        report_error: Optional[str] = None

        try:
            # ---- PLANNING ----
            state.transition(SessionState.PLANNING, "decompose query")
            planner = ResearchPlanner(llm=llm, loop=loop)
            plan_res = await planner.execute_with_retry({"query": query})
            if plan_res.metadata and plan_res.metadata.get("model"):
                loop.record_llm_usage(
                    plan_res.metadata["model"],
                    (plan_res.data or {}).get("usage"),
                )
            if not plan_res.success:
                raise RuntimeError(f"planning failed: {plan_res.error}")
            plan = plan_res.data["plan"]
            logger.info(
                "pipeline_planned",
                session_id=session_id,
                sub_queries=len(plan.sub_queries),
            )

            # ---- RESEARCH + CRITIQUE LOOP ----
            state.transition(SessionState.RESEARCHING, "execute plan")
            executor = ResearchStepExecutor(
                llm=llm, tools=registry, memory=memory, loop=loop,
            )
            critique_rounds = 0
            pending_subs: List[SubQuery] = list(plan.sub_queries)

            while pending_subs and state.is_active:
                sub = pending_subs.pop(0)
                try:
                    data = await self._research_subquery(
                        executor, loop, sub, query
                    )
                except BudgetExceeded as e:
                    termination_reason, termination_detail = e.reason, e.detail
                    state.transition_or_fail(SessionState.FAILED, e.detail)
                    break
                except Exception as e:
                    logger.error("subquery_exception", error=str(e))
                    continue

                all_findings.extend(data.get("findings", []))
                all_sources.extend(data.get("sources", []))

                if pending_subs or not state.is_active:
                    continue

                # Plan exhausted -> critic decides on follow-ups
                if (
                    critique_rounds < self.max_critique_rounds
                    and state.state == SessionState.RESEARCHING
                ):
                    state.transition(SessionState.CRITIQUING, "gap analysis")
                    critique_rounds += 1
                    crit = CriticAgent(llm=llm, loop=loop)
                    findings_summary = "\n".join(
                        memory.get_findings()[:40]
                    ) or "(no findings yet)"
                    crit_res = await crit.execute({
                        "query": query,
                        "findings_summary": findings_summary,
                    })
                    if crit_res.metadata and crit_res.metadata.get("model"):
                        loop.record_llm_usage(
                            crit_res.metadata["model"],
                            (crit_res.data or {}).get("usage"),
                        )
                    critique = (crit_res.data or {}).get("critique", {})
                    follow = critique.get("follow_up_queries", [])[:2]
                    if critique.get("needs_more_research") and follow:
                        pending_subs = [
                            SubQuery(query=q, rationale="critic follow-up")
                            for q in follow
                        ]
                        state.transition(
                            SessionState.RESEARCHING, "critic follow-up"
                        )
                        continue
                    state.transition(SessionState.SYNTHESIZING, "critique done")
                else:
                    state.transition(SessionState.SYNTHESIZING, "research done")

            # ---- SYNTHESIZE: persist findings to vector store ----
            if (
                state.state == SessionState.SYNTHESIZING
                and not state.is_terminal
            ):
                try:
                    await self._store_findings(loop, memory)
                except BudgetExceeded as e:
                    termination_reason, termination_detail = e.reason, e.detail
                    state.transition_or_fail(SessionState.FAILED, e.detail)

            # ---- REPORTING ----
            if (
                not state.is_terminal
                and state.state == SessionState.SYNTHESIZING
            ):
                try:
                    state.transition(SessionState.REPORTING, "generate report")
                except InvalidTransition:
                    state.state = SessionState.REPORTING

                finding_texts = [
                    f["text"] if isinstance(f, dict) else str(f)
                    for f in (memory.get_findings() or
                              [{"text": x["text"]} for x in all_findings])
                ]
                reporter = ReportGenerator(llm=llm, memory=memory, loop=loop)
                rep_res = await reporter.execute_with_retry({
                    "query": query,
                    "findings": finding_texts,
                    "sources": memory.get_sources(),
                })
                if rep_res.metadata and rep_res.metadata.get("model"):
                    loop.record_llm_usage(
                        rep_res.metadata["model"],
                        (rep_res.data or {}).get("usage"),
                    )

                if rep_res.success:
                    data = rep_res.data or {}
                    citations = [
                        Citation(**c) for c in data.get("citations", [])
                    ]
                    if not state.is_terminal:
                        state.transition(SessionState.COMPLETED, "done")
                    latency = time.monotonic() - start
                    return AgentOutput(
                        query=query,
                        answer=data.get("report", ""),
                        citations=citations,
                        tool_calls=self._tool_calls(loop),
                        steps_taken=loop.steps_taken,
                        latency_seconds=round(latency, 3),
                        cost_usd=round(loop.cost_usd, 6),
                        success=True,
                        metadata={
                            "session_id": session_id,
                            "termination": termination_reason,
                            "findings_count": len(all_findings),
                            "sources_count": len(all_sources),
                            "states": [h.to_state.value for h in state.history],
                        },
                    )
                report_error = f"report generation failed: {rep_res.error}"

            # ---- early termination / degraded output ----
            out = self._partial_output(
                query, loop, memory, all_findings, all_sources,
                start, termination_reason, termination_detail,
                error=report_error,
            )
            out.metadata["session_id"] = session_id
            out.metadata["states"] = [h.to_state.value for h in state.history]
            return out

        except BudgetExceeded as e:
            termination_reason, termination_detail = e.reason, e.detail
            state.transition_or_fail(SessionState.FAILED, e.detail)
            out = AgentOutput(
                query=query,
                answer=f"Research stopped: {e.detail}",
                tool_calls=self._tool_calls(loop),
                steps_taken=loop.steps_taken,
                latency_seconds=round(time.monotonic() - start, 3),
                cost_usd=round(loop.cost_usd, 6),
                success=False,
                error=e.detail,
                metadata={
                    "session_id": session_id,
                    "termination": termination_reason,
                },
            )
            return out
        except Exception as e:
            logger.exception("pipeline_fatal", error=str(e))
            state.transition_or_fail(SessionState.FAILED, str(e))
            return AgentOutput(
                query=query,
                answer="",
                tool_calls=self._tool_calls(loop),
                steps_taken=loop.steps_taken,
                latency_seconds=round(time.monotonic() - start, 3),
                cost_usd=round(loop.cost_usd, 6),
                success=False,
                error=f"pipeline error: {e}",
                metadata={"session_id": session_id},
            )
        finally:
            await registry.close_all()
