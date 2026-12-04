"""Persistent SQLite task queue, schedule store, and daily budget tracker.

Designed for 24/7 autonomous operation without requiring external database
services to be running. Thread/async-safe via an asyncio.Lock and WAL mode.
"""
import asyncio
import sqlite3
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional


@dataclass
class ResearchTask:
    """A queued or executed autonomous research task."""

    id: str
    query: str
    status: str  # pending | running | completed | failed | cancelled
    priority: int = 5
    depth: int = 0
    parent_task_id: Optional[str] = None
    schedule_id: Optional[str] = None
    max_steps: int = 25
    max_cost_usd: float = 2.0
    timeout_seconds: float = 1800.0
    created_at: float = 0.0
    started_at: Optional[float] = None
    completed_at: Optional[float] = None
    report_path: Optional[str] = None
    answer_preview: Optional[str] = None
    citations_count: int = 0
    cost_usd: float = 0.0
    steps_taken: int = 0
    error: Optional[str] = None
    retry_count: int = 0


@dataclass
class ResearchSchedule:
    """A recurring 24/7 research schedule."""

    id: str
    name: str
    query: str
    interval_seconds: int
    enabled: bool = True
    last_run_at: Optional[float] = None
    next_run_at: float = 0.0
    max_steps: int = 25
    max_cost_usd: float = 2.0
    created_at: float = 0.0


def _today_utc() -> str:
    return time.strftime("%Y-%m-%d", time.gmtime())


class TaskStore:
    """SQLite-backed persistent queue and schedule store for the 24/7 daemon."""

    def __init__(self, db_path: str = "./data/autonomous.db"):
        self.db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = asyncio.Lock()
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL;")
        self._init_schema()

    def _init_schema(self) -> None:
        cur = self._conn.cursor()
        cur.executescript(
            """
            CREATE TABLE IF NOT EXISTS research_tasks (
                id TEXT PRIMARY KEY,
                query TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                priority INTEGER NOT NULL DEFAULT 5,
                depth INTEGER NOT NULL DEFAULT 0,
                parent_task_id TEXT,
                schedule_id TEXT,
                max_steps INTEGER NOT NULL DEFAULT 25,
                max_cost_usd REAL NOT NULL DEFAULT 2.0,
                timeout_seconds REAL NOT NULL DEFAULT 1800.0,
                created_at REAL NOT NULL,
                started_at REAL,
                completed_at REAL,
                report_path TEXT,
                answer_preview TEXT,
                citations_count INTEGER NOT NULL DEFAULT 0,
                cost_usd REAL NOT NULL DEFAULT 0.0,
                steps_taken INTEGER NOT NULL DEFAULT 0,
                error TEXT,
                retry_count INTEGER NOT NULL DEFAULT 0
            );
            CREATE INDEX IF NOT EXISTS idx_tasks_status_prio
                ON research_tasks(status, priority DESC, created_at ASC);

            CREATE TABLE IF NOT EXISTS schedules (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                query TEXT NOT NULL,
                interval_seconds INTEGER NOT NULL,
                enabled INTEGER NOT NULL DEFAULT 1,
                last_run_at REAL,
                next_run_at REAL NOT NULL,
                max_steps INTEGER NOT NULL DEFAULT 25,
                max_cost_usd REAL NOT NULL DEFAULT 2.0,
                created_at REAL NOT NULL
            );

            CREATE TABLE IF NOT EXISTS daemon_state (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            """
        )
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    # ---------- tasks ----------

    @staticmethod
    def _row_to_task(row: sqlite3.Row) -> ResearchTask:
        return ResearchTask(**dict(row))

    async def enqueue_task(
        self,
        query: str,
        priority: int = 5,
        depth: int = 0,
        parent_task_id: Optional[str] = None,
        schedule_id: Optional[str] = None,
        max_steps: int = 25,
        max_cost_usd: float = 2.0,
        timeout_seconds: float = 1800.0,
    ) -> ResearchTask:
        now = time.time()
        task = ResearchTask(
            id=f"task-{uuid.uuid4().hex[:12]}",
            query=query.strip(),
            status="pending",
            priority=priority,
            depth=depth,
            parent_task_id=parent_task_id,
            schedule_id=schedule_id,
            max_steps=max_steps,
            max_cost_usd=max_cost_usd,
            timeout_seconds=timeout_seconds,
            created_at=now,
        )
        async with self._lock:
            self._conn.execute(
                """
                INSERT INTO research_tasks (
                    id, query, status, priority, depth, parent_task_id,
                    schedule_id, max_steps, max_cost_usd, timeout_seconds,
                    created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    task.id,
                    task.query,
                    task.status,
                    task.priority,
                    task.depth,
                    task.parent_task_id,
                    task.schedule_id,
                    task.max_steps,
                    task.max_cost_usd,
                    task.timeout_seconds,
                    task.created_at,
                ),
            )
            self._conn.commit()
        return task

    async def claim_next_task(self) -> Optional[ResearchTask]:
        """Atomically claim the highest-priority pending task."""
        async with self._lock:
            row = self._conn.execute(
                """
                SELECT * FROM research_tasks
                WHERE status = 'pending'
                ORDER BY priority DESC, created_at ASC
                LIMIT 1
                """
            ).fetchone()
            if not row:
                return None
            now = time.time()
            self._conn.execute(
                "UPDATE research_tasks SET status = 'running', started_at = ? WHERE id = ?",
                (now, row["id"]),
            )
            self._conn.commit()
            updated = self._conn.execute(
                "SELECT * FROM research_tasks WHERE id = ?", (row["id"],)
            ).fetchone()
            return self._row_to_task(updated)

    async def complete_task(
        self,
        task_id: str,
        report_path: Optional[str],
        answer_preview: str,
        citations_count: int,
        cost_usd: float,
        steps_taken: int,
    ) -> None:
        async with self._lock:
            self._conn.execute(
                """
                UPDATE research_tasks
                SET status = 'completed',
                    completed_at = ?,
                    report_path = ?,
                    answer_preview = ?,
                    citations_count = ?,
                    cost_usd = ?,
                    steps_taken = ?,
                    error = NULL
                WHERE id = ?
                """,
                (
                    time.time(),
                    report_path,
                    answer_preview[:1000],
                    citations_count,
                    cost_usd,
                    steps_taken,
                    task_id,
                ),
            )
            self._conn.commit()

    async def fail_or_requeue_task(
        self,
        task_id: str,
        error: str,
        max_retries: int = 3,
        cost_usd: float = 0.0,
        steps_taken: int = 0,
    ) -> str:
        """Requeue if retries remain, otherwise mark failed. Returns new status."""
        async with self._lock:
            row = self._conn.execute(
                "SELECT retry_count FROM research_tasks WHERE id = ?", (task_id,)
            ).fetchone()
            retries = (row["retry_count"] if row else 0) + 1
            if retries <= max_retries:
                new_status = "pending"
                self._conn.execute(
                    """
                    UPDATE research_tasks
                    SET status = 'pending',
                        retry_count = ?,
                        error = ?,
                        cost_usd = cost_usd + ?,
                        steps_taken = steps_taken + ?
                    WHERE id = ?
                    """,
                    (retries, error[:500], cost_usd, steps_taken, task_id),
                )
            else:
                new_status = "failed"
                self._conn.execute(
                    """
                    UPDATE research_tasks
                    SET status = 'failed',
                        completed_at = ?,
                        retry_count = ?,
                        error = ?,
                        cost_usd = cost_usd + ?,
                        steps_taken = steps_taken + ?
                    WHERE id = ?
                    """,
                    (time.time(), retries, error[:500], cost_usd, steps_taken, task_id),
                )
            self._conn.commit()
        return new_status

    async def cancel_task(self, task_id: str) -> bool:
        async with self._lock:
            cur = self._conn.execute(
                "UPDATE research_tasks SET status = 'cancelled', completed_at = ? "
                "WHERE id = ? AND status = 'pending'",
                (time.time(), task_id),
            )
            self._conn.commit()
            return cur.rowcount > 0

    async def recover_stale_tasks(self) -> int:
        """Reset any tasks left in 'running' state after a crash/restart."""
        async with self._lock:
            cur = self._conn.execute(
                "UPDATE research_tasks SET status = 'pending', started_at = NULL "
                "WHERE status = 'running'"
            )
            self._conn.commit()
            return cur.rowcount

    async def get_task(self, task_id: str) -> Optional[ResearchTask]:
        async with self._lock:
            row = self._conn.execute(
                "SELECT * FROM research_tasks WHERE id = ?", (task_id,)
            ).fetchone()
            return self._row_to_task(row) if row else None

    async def list_tasks(
        self, status: Optional[str] = None, limit: int = 50
    ) -> List[ResearchTask]:
        async with self._lock:
            if status:
                rows = self._conn.execute(
                    "SELECT * FROM research_tasks WHERE status = ? "
                    "ORDER BY created_at DESC LIMIT ?",
                    (status, limit),
                ).fetchall()
            else:
                rows = self._conn.execute(
                    "SELECT * FROM research_tasks ORDER BY created_at DESC LIMIT ?",
                    (limit,),
                ).fetchall()
            return [self._row_to_task(r) for r in rows]

    # ---------- schedules ----------

    @staticmethod
    def _row_to_schedule(row: sqlite3.Row) -> ResearchSchedule:
        d = dict(row)
        d["enabled"] = bool(d["enabled"])
        return ResearchSchedule(**d)

    async def add_schedule(
        self,
        name: str,
        query: str,
        interval_seconds: int,
        max_steps: int = 25,
        max_cost_usd: float = 2.0,
        run_immediately: bool = True,
    ) -> ResearchSchedule:
        now = time.time()
        sched = ResearchSchedule(
            id=f"sched-{uuid.uuid4().hex[:10]}",
            name=name.strip(),
            query=query.strip(),
            interval_seconds=max(60, int(interval_seconds)),
            enabled=True,
            last_run_at=None,
            next_run_at=now if run_immediately else now + max(60, int(interval_seconds)),
            max_steps=max_steps,
            max_cost_usd=max_cost_usd,
            created_at=now,
        )
        async with self._lock:
            self._conn.execute(
                """
                INSERT INTO schedules (
                    id, name, query, interval_seconds, enabled,
                    last_run_at, next_run_at, max_steps, max_cost_usd, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    sched.id,
                    sched.name,
                    sched.query,
                    sched.interval_seconds,
                    1,
                    sched.last_run_at,
                    sched.next_run_at,
                    sched.max_steps,
                    sched.max_cost_usd,
                    sched.created_at,
                ),
            )
            self._conn.commit()
        return sched

    async def list_schedules(self) -> List[ResearchSchedule]:
        async with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM schedules ORDER BY created_at DESC"
            ).fetchall()
            return [self._row_to_schedule(r) for r in rows]

    async def delete_schedule(self, schedule_id: str) -> bool:
        async with self._lock:
            cur = self._conn.execute(
                "DELETE FROM schedules WHERE id = ?", (schedule_id,)
            )
            self._conn.commit()
            return cur.rowcount > 0

    async def pop_due_schedules(self) -> List[ResearchSchedule]:
        """Return due enabled schedules and advance their next_run_at."""
        now = time.time()
        due: List[ResearchSchedule] = []
        async with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM schedules WHERE enabled = 1 AND next_run_at <= ?",
                (now,),
            ).fetchall()
            for r in rows:
                sched = self._row_to_schedule(r)
                due.append(sched)
                self._conn.execute(
                    "UPDATE schedules SET last_run_at = ?, next_run_at = ? WHERE id = ?",
                    (now, now + sched.interval_seconds, sched.id),
                )
            if rows:
                self._conn.commit()
        return due

    # ---------- daemon state & daily budget ----------

    async def set_state(self, key: str, value: str) -> None:
        async with self._lock:
            self._conn.execute(
                "INSERT INTO daemon_state (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, value),
            )
            self._conn.commit()

    async def get_state(self, key: str, default: Optional[str] = None) -> Optional[str]:
        async with self._lock:
            row = self._conn.execute(
                "SELECT value FROM daemon_state WHERE key = ?", (key,)
            ).fetchone()
            return row["value"] if row else default

    async def get_daily_cost(self) -> float:
        raw = await self.get_state(f"daily_cost_{_today_utc()}", "0.0")
        try:
            return float(raw or 0.0)
        except ValueError:
            return 0.0

    async def add_daily_cost(self, amount: float) -> float:
        key = f"daily_cost_{_today_utc()}"
        async with self._lock:
            row = self._conn.execute(
                "SELECT value FROM daemon_state WHERE key = ?", (key,)
            ).fetchone()
            current = float(row["value"]) if row else 0.0
            updated = current + max(0.0, float(amount))
            self._conn.execute(
                "INSERT INTO daemon_state (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, f"{updated:.6f}"),
            )
            self._conn.commit()
            return updated

    async def stats(self) -> Dict[str, Any]:
        async with self._lock:
            counts = {}
            for st in ("pending", "running", "completed", "failed", "cancelled"):
                row = self._conn.execute(
                    "SELECT COUNT(*) AS c FROM research_tasks WHERE status = ?", (st,)
                ).fetchone()
                counts[st] = row["c"]
            sched_row = self._conn.execute(
                "SELECT COUNT(*) AS c FROM schedules WHERE enabled = 1"
            ).fetchone()
        return {
            "tasks": counts,
            "active_schedules": sched_row["c"],
            "daily_cost_usd": round(await self.get_daily_cost(), 6),
        }
