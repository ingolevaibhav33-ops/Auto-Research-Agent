"""Unit tests for TaskStore, AutonomousResearchDaemon, and 24/7 API endpoints."""
import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

from evaluation.types import AgentOutput, Citation
from orchestration.daemon import AutonomousResearchDaemon
from orchestration.task_store import TaskStore


@pytest.mark.asyncio
async def test_task_store_priority_and_recovery(tmp_path: Path):
    store = TaskStore(str(tmp_path / "test.db"))
    try:
        t_low = await store.enqueue_task("low prio", priority=2)
        t_high = await store.enqueue_task("high prio", priority=9)

        claimed = await store.claim_next_task()
        assert claimed is not None
        assert claimed.id == t_high.id
        assert claimed.status == "running"

        # Simulate crash recovery
        recovered = await store.recover_stale_tasks()
        assert recovered == 1

        claimed_again = await store.claim_next_task()
        assert claimed_again is not None
        assert claimed_again.id == t_high.id

        # Complete high, then claim low
        await store.complete_task(t_high.id, "r.md", "ans", 2, 0.05, 4)
        next_t = await store.claim_next_task()
        assert next_t is not None
        assert next_t.id == t_low.id
    finally:
        store.close()


@pytest.mark.asyncio
async def test_task_store_requeue_and_fail(tmp_path: Path):
    store = TaskStore(str(tmp_path / "test.db"))
    try:
        t = await store.enqueue_task("flaky query")
        await store.claim_next_task()
        s1 = await store.fail_or_requeue_task(t.id, "err1", max_retries=1)
        assert s1 == "pending"

        await store.claim_next_task()
        s2 = await store.fail_or_requeue_task(t.id, "err2", max_retries=1)
        assert s2 == "failed"
    finally:
        store.close()


@pytest.mark.asyncio
async def test_task_store_schedules_and_daily_cost(tmp_path: Path):
    store = TaskStore(str(tmp_path / "test.db"))
    try:
        sched = await store.add_schedule(
            name="daily-ai",
            query="AI news",
            interval_seconds=3600,
            run_immediately=True,
        )
        due = await store.pop_due_schedules()
        assert len(due) == 1
        assert due[0].id == sched.id

        # Second pop should be empty until interval elapses
        assert await store.pop_due_schedules() == []

        total = await store.add_daily_cost(0.25)
        assert total == pytest.approx(0.25)
        total2 = await store.add_daily_cost(0.15)
        assert total2 == pytest.approx(0.40)
    finally:
        store.close()


@pytest.mark.asyncio
async def test_daemon_runs_task_and_saves_report(tmp_path: Path):
    store = TaskStore(str(tmp_path / "daemon.db"))
    reports_dir = tmp_path / "reports"

    fake_out = AgentOutput(
        query="Quantum computing 2026",
        answer="Detailed research answer about quantum computing.",
        citations=[Citation(source_id="s1", url="https://example.com", title="Example", verified=True)],
        steps_taken=3,
        latency_seconds=1.2,
        cost_usd=0.01,
        success=True,
    )
    fake_pipeline = MagicMock()
    fake_pipeline.run = AsyncMock(return_value=fake_out)

    daemon = AutonomousResearchDaemon(
        store=store,
        pipeline_factory=lambda limits: fake_pipeline,
        reports_dir=str(reports_dir),
        poll_interval_seconds=0.5,
        daily_budget_usd=5.0,
        auto_follow_up=False,
    )

    try:
        task = await store.enqueue_task("Quantum computing 2026")
        await daemon.start()

        for _ in range(40):
            updated = await store.get_task(task.id)
            if updated and updated.status == "completed":
                break
            await asyncio.sleep(0.1)

        updated = await store.get_task(task.id)
        assert updated is not None
        assert updated.status == "completed"
        assert updated.citations_count == 1
        assert updated.report_path is not None
        assert Path(updated.report_path).exists()
        assert "Detailed research answer" in Path(updated.report_path).read_text(encoding="utf-8")

        st = await daemon.status()
        assert st["running"] is True
        assert st["completed_in_session"] == 1
        assert st["daily_cost_usd"] == pytest.approx(0.01)
    finally:
        await daemon.stop()
        store.close()
