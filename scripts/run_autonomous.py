"""24/7 Autonomous Research Agent runner.

Usage:
    # Run 24/7 daemon + FastAPI dashboard/API on http://localhost:8000
    python scripts/run_autonomous.py

    # Seed initial research topics and a recurring schedule
    python scripts/run_autonomous.py \
        --topic "Latest breakthroughs in autonomous AI agents" \
        --schedule "ai-news|Weekly AI agent benchmarks and frameworks|86400"

    # Run headless worker only (no HTTP server)
    python scripts/run_autonomous.py --no-api
"""
import argparse
import asyncio
import os
import signal
import sys
from pathlib import Path
from typing import List

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.settings import get_settings  # noqa: E402
from orchestration.daemon import AutonomousResearchDaemon  # noqa: E402
from orchestration.task_store import TaskStore  # noqa: E402


async def _seed_initial(
    store: TaskStore, topics: List[str], schedules: List[str]
) -> None:
    existing_tasks = await store.list_tasks(limit=200)
    existing_queries = {t.query for t in existing_tasks if t.status in ("pending", "running")}
    for q in topics:
        q_clean = q.strip()
        if q_clean and q_clean not in existing_queries:
            t = await store.enqueue_task(query=q_clean)
            print(f"[seed] Enqueued task {t.id}: {q_clean}")

    existing_scheds = await store.list_schedules()
    existing_names = {s.name for s in existing_scheds}
    for spec in schedules:
        parts = [p.strip() for p in spec.split("|")]
        if len(parts) < 2:
            print(f"[warn] Ignoring invalid --schedule '{spec}' (expected name|query|seconds)")
            continue
        name, query = parts[0], parts[1]
        interval = int(parts[2]) if len(parts) >= 3 else 3600
        if name not in existing_names:
            s = await store.add_schedule(name=name, query=query, interval_seconds=interval)
            print(f"[seed] Added schedule {s.id} ({s.name}, every {s.interval_seconds}s)")


async def _run_headless(args: argparse.Namespace) -> int:
    settings = get_settings()
    store = TaskStore(db_path=settings.daemon_db_path)
    await _seed_initial(store, args.topic or [], args.schedule or [])

    daemon = AutonomousResearchDaemon(
        store=store,
        reports_dir=settings.daemon_reports_dir,
        poll_interval_seconds=args.poll_interval or settings.daemon_poll_interval_seconds,
        daily_budget_usd=args.daily_budget or settings.daemon_daily_budget_usd,
        auto_follow_up=settings.daemon_auto_follow_up,
        max_follow_up_depth=settings.daemon_max_follow_up_depth,
        max_task_retries=settings.daemon_max_task_retries,
    )
    await daemon.start()
    print("Autonomous 24/7 Research Daemon running (headless). Press Ctrl+C to stop.")

    stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop_event.set)
        except NotImplementedError:
            pass

    try:
        while not stop_event.is_set():
            await asyncio.sleep(1.0)
    except (KeyboardInterrupt, asyncio.CancelledError):
        pass
    finally:
        await daemon.stop()
        store.close()
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Run 24/7 Autonomous Research Agent")
    parser.add_argument("--topic", action="append", default=[], help="Initial research topic to queue")
    parser.add_argument(
        "--schedule",
        action="append",
        default=[],
        help="Recurring schedule as 'name|query|interval_seconds'",
    )
    parser.add_argument("--no-api", action="store_true", help="Run headless daemon without HTTP API")
    parser.add_argument("--host", default=None, help="API bind host (default from settings)")
    parser.add_argument("--port", type=int, default=None, help="API bind port (default 8000)")
    parser.add_argument("--daily-budget", type=float, default=None, help="Daily USD budget cap")
    parser.add_argument("--poll-interval", type=float, default=None, help="Poll interval seconds")
    args = parser.parse_args()

    if args.daily_budget is not None:
        os.environ["DAEMON_DAILY_BUDGET_USD"] = str(args.daily_budget)
    if args.poll_interval is not None:
        os.environ["DAEMON_POLL_INTERVAL_SECONDS"] = str(args.poll_interval)

    if args.no_api:
        return asyncio.run(_run_headless(args))

    settings = get_settings()
    if args.topic or args.schedule:
        store = TaskStore(db_path=settings.daemon_db_path)
        asyncio.run(_seed_initial(store, args.topic, args.schedule))
        store.close()

    import uvicorn

    host = args.host or settings.api_host
    port = args.port or settings.api_port
    print(f"Starting 24/7 Autonomous Research Agent + Dashboard on http://{host}:{port}")
    uvicorn.run("api.app:app", host=host, port=port, log_level="info")
    return 0


if __name__ == "__main__":
    sys.exit(main())
