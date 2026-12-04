"""24/7 Autonomous Research Daemon.

Continuously polls the persistent TaskStore for queued research tasks and
due recurring schedules, runs DeepResearchPipeline within per-task and daily
cost budgets, saves Markdown + JSON reports, indexes findings into ChromaDB,
and optionally discovers follow-up research questions.
"""
import asyncio
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import structlog

from evaluation.types import AgentOutput
from orchestration.loop import LoopLimits
from orchestration.task_store import ResearchTask, TaskStore
from providers.llm.base import LLMMessage
from researcher.pipeline import DeepResearchPipeline

logger = structlog.get_logger(__name__)

PipelineFactory = Callable[[LoopLimits], DeepResearchPipeline]


def _slugify(text: str, max_len: int = 48) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", text.lower()).strip("-")
    return (slug[:max_len] or "research").strip("-")


class AutonomousResearchDaemon:
    """Background 24/7 research worker loop."""

    def __init__(
        self,
        store: TaskStore,
        pipeline_factory: Optional[PipelineFactory] = None,
        reports_dir: str = "./reports/autonomous",
        poll_interval_seconds: float = 10.0,
        daily_budget_usd: float = 10.0,
        auto_follow_up: bool = True,
        max_follow_up_depth: int = 1,
        max_task_retries: int = 3,
    ):
        self.store = store
        self.pipeline_factory = pipeline_factory or (
            lambda limits: DeepResearchPipeline(limits=limits)
        )
        self.reports_dir = Path(reports_dir)
        self.reports_dir.mkdir(parents=True, exist_ok=True)
        self.poll_interval_seconds = max(0.5, float(poll_interval_seconds))
        self.daily_budget_usd = float(daily_budget_usd)
        self.auto_follow_up = auto_follow_up
        self.max_follow_up_depth = max_follow_up_depth
        self.max_task_retries = max_task_retries

        self._stop_event = asyncio.Event()
        self._wake_event = asyncio.Event()
        self._task: Optional[asyncio.Task] = None
        self._paused = False

        self.started_at: Optional[float] = None
        self.last_heartbeat: Optional[float] = None
        self.current_task_id: Optional[str] = None
        self.current_query: Optional[str] = None
        self.completed_in_session: int = 0
        self.failed_in_session: int = 0
        self.last_error: Optional[str] = None

    @property
    def is_running(self) -> bool:
        return self._task is not None and not self._task.done()

    @property
    def is_paused(self) -> bool:
        return self._paused

    def notify(self) -> None:
        """Wake the daemon immediately when a new task or schedule arrives."""
        self._wake_event.set()

    def pause(self) -> None:
        self._paused = True
        logger.info("daemon_paused")

    def resume(self) -> None:
        self._paused = False
        self.notify()
        logger.info("daemon_resumed")

    async def start(self) -> None:
        if self.is_running:
            return
        recovered = await self.store.recover_stale_tasks()
        if recovered:
            logger.info("daemon_recovered_stale_tasks", count=recovered)
        self._stop_event.clear()
        self.started_at = time.time()
        self._task = asyncio.create_task(self._run_loop(), name="autonomous-research-daemon")
        logger.info(
            "daemon_started",
            poll_interval=self.poll_interval_seconds,
            daily_budget_usd=self.daily_budget_usd,
        )

    async def stop(self, timeout: float = 15.0) -> None:
        self._stop_event.set()
        self._wake_event.set()
        if self._task is not None:
            try:
                await asyncio.wait_for(self._task, timeout=timeout)
            except asyncio.TimeoutError:
                self._task.cancel()
                try:
                    await self._task
                except asyncio.CancelledError:
                    pass
            self._task = None
        logger.info("daemon_stopped")

    async def _wait_or_wake(self, seconds: float) -> None:
        self._wake_event.clear()
        stop_wait = asyncio.create_task(self._stop_event.wait())
        wake_wait = asyncio.create_task(self._wake_event.wait())
        try:
            await asyncio.wait(
                {stop_wait, wake_wait},
                timeout=seconds,
                return_when=asyncio.FIRST_COMPLETED,
            )
        finally:
            stop_wait.cancel()
            wake_wait.cancel()

    def _save_report(self, task: ResearchTask, out: AgentOutput) -> Path:
        ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        stem = f"{ts}_{task.id}_{_slugify(task.query)}"
        md_path = self.reports_dir / f"{stem}.md"
        json_path = self.reports_dir / f"{stem}.json"

        lines = [
            f"# {task.query}",
            "",
            f"- **Task ID**: `{task.id}`",
            f"- **Completed (UTC)**: {datetime.now(timezone.utc).isoformat()}",
            f"- **Steps**: {out.steps_taken} | **Latency**: {out.latency_seconds}s | **Cost**: ${out.cost_usd:.4f}",
            f"- **Sources**: {len(out.citations)}",
            "",
            "---",
            "",
            out.answer or "(No answer produced)",
            "",
        ]
        if out.citations:
            lines.append("## Citations")
            lines.append("")
            for c in out.citations:
                title = c.title or c.url or c.source_id
                if c.url:
                    lines.append(f"- [{title}]({c.url}) (`{c.source_id}`)")
                else:
                    lines.append(f"- {title} (`{c.source_id}`)")
            lines.append("")

        md_path.write_text("\n".join(lines), encoding="utf-8")

        payload = {
            "task_id": task.id,
            "query": task.query,
            "depth": task.depth,
            "parent_task_id": task.parent_task_id,
            "schedule_id": task.schedule_id,
            "completed_at": datetime.now(timezone.utc).isoformat(),
            "success": out.success,
            "error": out.error,
            "steps_taken": out.steps_taken,
            "latency_seconds": out.latency_seconds,
            "cost_usd": out.cost_usd,
            "citations": [
                {
                    "source_id": c.source_id,
                    "url": c.url,
                    "title": c.title,
                    "verified": c.verified,
                }
                for c in out.citations
            ],
            "tool_calls": [
                {
                    "tool_name": t.tool_name,
                    "success": t.success,
                    "error": t.error,
                    "latency_ms": t.latency_ms,
                    "cost_usd": t.cost_usd,
                }
                for t in out.tool_calls
            ],
            "metadata": out.metadata,
            "answer": out.answer,
        }
        json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return md_path

    async def _discover_follow_ups(
        self, task: ResearchTask, out: AgentOutput, pipeline: DeepResearchPipeline
    ) -> List[str]:
        """Ask the pipeline LLM for 1-2 high-value follow-up research questions."""
        if not self.auto_follow_up or task.depth >= self.max_follow_up_depth:
            return []
        if not out.success or not out.answer:
            return []
        try:
            llm = pipeline._get_llm()
            prompt = (
                "Based on this completed research report, identify at most 1 concrete, "
                "high-value follow-up research question that would deepen or verify "
                "an important open thread. If the topic is already thoroughly covered, "
                "return an empty JSON array [].\n\n"
                f"Original Query: {task.query}\n\n"
                f"Report Excerpt:\n{out.answer[:2000]}\n\n"
                'Respond ONLY with a JSON array of strings, e.g. ["question 1"] or [].'
            )
            resp = await llm.chat_completion(
                [
                    LLMMessage(role="system", content="You output only valid JSON arrays."),
                    LLMMessage(role="user", content=prompt),
                ],
                temperature=0.2,
                max_tokens=200,
            )
            raw = (resp.content or "").strip()
            m = re.search(r"\[.*\]", raw, re.DOTALL)
            if not m:
                return []
            items = json.loads(m.group(0))
            if not isinstance(items, list):
                return []
            return [str(q).strip() for q in items if isinstance(q, str) and q.strip()][:1]
        except Exception as e:
            logger.debug("follow_up_discovery_skipped", error=str(e))
            return []

    async def _execute_task(self, task: ResearchTask) -> None:
        self.current_task_id = task.id
        self.current_query = task.query
        logger.info("daemon_task_started", task_id=task.id, query=task.query[:120], depth=task.depth)

        limits = LoopLimits(
            max_steps=task.max_steps,
            max_cost_usd=task.max_cost_usd,
            timeout_seconds=task.timeout_seconds,
        )
        pipeline = self.pipeline_factory(limits)
        try:
            out = await pipeline.run(task.query)
            await self.store.add_daily_cost(out.cost_usd)

            if out.success:
                report_path = self._save_report(task, out)
                await self.store.complete_task(
                    task_id=task.id,
                    report_path=str(report_path),
                    answer_preview=out.answer or "",
                    citations_count=len(out.citations),
                    cost_usd=out.cost_usd,
                    steps_taken=out.steps_taken,
                )
                self.completed_in_session += 1
                self.last_error = None
                logger.info(
                    "daemon_task_completed",
                    task_id=task.id,
                    report=str(report_path),
                    cost_usd=out.cost_usd,
                    citations=len(out.citations),
                )

                follow_ups = await self._discover_follow_ups(task, out, pipeline)
                for fq in follow_ups:
                    child = await self.store.enqueue_task(
                        query=fq,
                        priority=max(1, task.priority - 2),
                        depth=task.depth + 1,
                        parent_task_id=task.id,
                        max_steps=task.max_steps,
                        max_cost_usd=task.max_cost_usd,
                        timeout_seconds=task.timeout_seconds,
                    )
                    logger.info(
                        "daemon_follow_up_queued",
                        parent_id=task.id,
                        child_id=child.id,
                        query=fq[:120],
                    )
            else:
                err_msg = out.error or "Pipeline returned unsuccessful output"
                self.last_error = err_msg
                new_status = await self.store.fail_or_requeue_task(
                    task_id=task.id,
                    error=err_msg,
                    max_retries=self.max_task_retries,
                    cost_usd=out.cost_usd,
                    steps_taken=out.steps_taken,
                )
                if new_status == "failed":
                    self.failed_in_session += 1
                logger.warning(
                    "daemon_task_unsuccessful",
                    task_id=task.id,
                    new_status=new_status,
                    error=err_msg,
                )
        except Exception as e:
            err_msg = f"{type(e).__name__}: {e}"
            self.last_error = err_msg
            new_status = await self.store.fail_or_requeue_task(
                task_id=task.id,
                error=err_msg,
                max_retries=self.max_task_retries,
            )
            if new_status == "failed":
                self.failed_in_session += 1
            logger.exception("daemon_task_exception", task_id=task.id, error=err_msg)
        finally:
            self.current_task_id = None
            self.current_query = None

    async def _run_loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                now = time.time()
                self.last_heartbeat = now
                await self.store.set_state("last_heartbeat", str(now))

                if self._paused:
                    await self._wait_or_wake(self.poll_interval_seconds)
                    continue

                daily_cost = await self.store.get_daily_cost()
                if daily_cost >= self.daily_budget_usd:
                    logger.warning(
                        "daemon_daily_budget_exhausted",
                        daily_cost=daily_cost,
                        daily_budget=self.daily_budget_usd,
                    )
                    await self._wait_or_wake(max(self.poll_interval_seconds, 60.0))
                    continue

                due_schedules = await self.store.pop_due_schedules()
                for sched in due_schedules:
                    t = await self.store.enqueue_task(
                        query=sched.query,
                        priority=7,
                        depth=0,
                        schedule_id=sched.id,
                        max_steps=sched.max_steps,
                        max_cost_usd=sched.max_cost_usd,
                    )
                    logger.info(
                        "daemon_schedule_triggered",
                        schedule_id=sched.id,
                        task_id=t.id,
                        name=sched.name,
                    )

                task = await self.store.claim_next_task()
                if task is None:
                    await self._wait_or_wake(self.poll_interval_seconds)
                    continue

                await self._execute_task(task)
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.last_error = str(e)
                logger.exception("daemon_loop_error", error=str(e))
                await self._wait_or_wake(min(self.poll_interval_seconds, 5.0))

    async def status(self) -> Dict[str, Any]:
        store_stats = await self.store.stats()
        return {
            "running": self.is_running,
            "paused": self._paused,
            "started_at": self.started_at,
            "last_heartbeat": self.last_heartbeat,
            "current_task_id": self.current_task_id,
            "current_query": self.current_query,
            "completed_in_session": self.completed_in_session,
            "failed_in_session": self.failed_in_session,
            "daily_budget_usd": self.daily_budget_usd,
            "auto_follow_up": self.auto_follow_up,
            "last_error": self.last_error,
            **store_stats,
        }
