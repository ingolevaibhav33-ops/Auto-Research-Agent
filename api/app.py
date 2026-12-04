"""FastAPI application exposing the research pipeline and 24/7 autonomous daemon."""
from contextlib import asynccontextmanager
from dataclasses import asdict
from pathlib import Path
from typing import Any, Dict, List, Optional

import structlog
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse, PlainTextResponse

from api.schemas import (
    DaemonStatusOut,
    HealthResponse,
    ResearchRequest,
    ResearchResponse,
    ScheduleCreateRequest,
    ScheduleOut,
    TaskEnqueueRequest,
    TaskOut,
)
from config.settings import get_settings
from orchestration.daemon import AutonomousResearchDaemon
from orchestration.loop import LoopLimits
from orchestration.task_store import TaskStore
from researcher.pipeline import DeepResearchPipeline

logger = structlog.get_logger(__name__)

_store: Optional[TaskStore] = None
_daemon: Optional[AutonomousResearchDaemon] = None


def get_store() -> TaskStore:
    if _store is None:
        raise HTTPException(status_code=503, detail="Task store not initialized")
    return _store


def get_daemon() -> AutonomousResearchDaemon:
    if _daemon is None:
        raise HTTPException(status_code=503, detail="Autonomous daemon not initialized")
    return _daemon


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _store, _daemon
    settings = get_settings()
    _store = TaskStore(db_path=settings.daemon_db_path)
    _daemon = AutonomousResearchDaemon(
        store=_store,
        reports_dir=settings.daemon_reports_dir,
        poll_interval_seconds=settings.daemon_poll_interval_seconds,
        daily_budget_usd=settings.daemon_daily_budget_usd,
        auto_follow_up=settings.daemon_auto_follow_up,
        max_follow_up_depth=settings.daemon_max_follow_up_depth,
        max_task_retries=settings.daemon_max_task_retries,
    )
    if settings.daemon_enabled:
        await _daemon.start()
    try:
        yield
    finally:
        if _daemon is not None:
            await _daemon.stop()
        if _store is not None:
            _store.close()
        _daemon = None
        _store = None


app = FastAPI(
    title="Autonomous 24/7 Research Agent API",
    version="0.2.0",
    lifespan=lifespan,
)


@app.get("/", response_class=HTMLResponse)
async def dashboard() -> str:
    """Lightweight live dashboard for the 24/7 autonomous research agent."""
    return """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>Autonomous 24/7 Research Agent</title>
<style>
  body { font-family: system-ui, -apple-system, sans-serif; margin: 24px; background: #0f172a; color: #e2e8f0; }
  h1, h2 { margin-top: 0; }
  .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); gap: 16px; margin-bottom: 20px; }
  .card { background: #1e293b; border: 1px solid #334155; border-radius: 10px; padding: 16px; }
  input, button { padding: 8px 12px; border-radius: 6px; border: 1px solid #475569; background: #0f172a; color: #f8fafc; }
  button { background: #2563eb; border-color: #2563eb; cursor: pointer; font-weight: 600; }
  button.secondary { background: #334155; border-color: #475569; }
  .row { display: flex; gap: 8px; margin-top: 8px; flex-wrap: wrap; }
  .row input[type=text] { flex: 1; min-width: 200px; }
  table { width: 100%; border-collapse: collapse; font-size: 14px; }
  th, td { text-align: left; padding: 8px; border-bottom: 1px solid #334155; vertical-align: top; }
  .badge { padding: 2px 8px; border-radius: 999px; font-size: 12px; font-weight: 600; }
  .completed { background: #14532d; color: #86efac; }
  .running { background: #1e3a8a; color: #93c5fd; }
  .pending { background: #78350f; color: #fde68a; }
  .failed { background: #7f1d1d; color: #fca5a5; }
  pre { white-space: pre-wrap; background: #0f172a; padding: 12px; border-radius: 8px; max-height: 400px; overflow: auto; }
</style>
</head>
<body>
  <h1>Autonomous 24/7 Research Agent</h1>
  <div class="grid">
    <div class="card">
      <h2>Daemon Status</h2>
      <div id="status">Loading...</div>
      <div class="row">
        <button onclick="fetch('/api/v1/daemon/pause',{method:'POST'}).then(refresh)">Pause</button>
        <button class="secondary" onclick="fetch('/api/v1/daemon/resume',{method:'POST'}).then(refresh)">Resume</button>
        <button class="secondary" onclick="refresh()">Refresh</button>
      </div>
    </div>
    <div class="card">
      <h2>Enqueue Research Task</h2>
      <div class="row">
        <input id="q" type="text" placeholder="Enter research topic or question..." />
        <button onclick="enqueue()">Queue</button>
      </div>
      <h2 style="margin-top:16px">Add Recurring Schedule</h2>
      <div class="row">
        <input id="sname" type="text" placeholder="Schedule name" />
        <input id="squery" type="text" placeholder="Recurring query..." />
        <input id="sinterval" type="number" value="3600" min="60" style="width:90px" title="Interval (seconds)" />
        <button onclick="addSchedule()">Add</button>
      </div>
    </div>
  </div>
  <div class="card" style="margin-bottom:20px">
    <h2>Task Queue &amp; History</h2>
    <table><thead><tr><th>Status</th><th>Query</th><th>Steps / Cost</th><th>Report</th></tr></thead><tbody id="tasks"></tbody></table>
  </div>
  <div class="card">
    <h2>Report Viewer</h2>
    <pre id="report">Select a completed report above to view it.</pre>
  </div>
<script>
async function refresh() {
  const s = await (await fetch('/api/v1/daemon/status')).json();
  document.getElementById('status').innerHTML =
    `<b>Running:</b> ${s.running} | <b>Paused:</b> ${s.paused}<br/>` +
    `<b>Current:</b> ${s.current_query || '(idle)'}<br/>` +
    `<b>Daily Cost:</b> $${s.daily_cost_usd.toFixed(4)} / $${s.daily_budget_usd}<br/>` +
    `<b>Tasks:</b> pending=${s.tasks.pending||0}, running=${s.tasks.running||0}, completed=${s.tasks.completed||0}, failed=${s.tasks.failed||0} | <b>Schedules:</b> ${s.active_schedules}`;
  const tasks = await (await fetch('/api/v1/tasks?limit=25')).json();
  document.getElementById('tasks').innerHTML = tasks.map(t => {
    const fname = t.report_path ? t.report_path.split(/[\\\\/]/).pop() : '';
    const link = fname ? `<a href="#" onclick="viewReport('${fname}');return false;" style="color:#60a5fa">${fname}</a>` : (t.error || '-');
    return `<tr><td><span class="badge ${t.status}">${t.status}</span></td><td>${t.query}</td><td>${t.steps_taken} / $${t.cost_usd.toFixed(4)}</td><td>${link}</td></tr>`;
  }).join('');
}
async function enqueue() {
  const q = document.getElementById('q').value.trim();
  if (!q) return;
  await fetch('/api/v1/tasks', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({query:q})});
  document.getElementById('q').value = '';
  refresh();
}
async function addSchedule() {
  const name = document.getElementById('sname').value.trim();
  const query = document.getElementById('squery').value.trim();
  const interval_seconds = parseInt(document.getElementById('sinterval').value || '3600', 10);
  if (!name || !query) return;
  await fetch('/api/v1/schedules', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({name, query, interval_seconds})});
  document.getElementById('sname').value = '';
  document.getElementById('squery').value = '';
  refresh();
}
async function viewReport(name) {
  const txt = await (await fetch('/api/v1/reports/' + encodeURIComponent(name))).text();
  document.getElementById('report').textContent = txt;
}
refresh();
setInterval(refresh, 5000);
</script>
</body>
</html>"""


@app.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        version="0.2.0",
        daemon_running=_daemon.is_running if _daemon else False,
    )


@app.post("/api/v1/research", response_model=ResearchResponse)
async def research(req: ResearchRequest) -> ResearchResponse:
    """Run a synchronous deep-research query."""
    settings = get_settings()
    limits = LoopLimits(
        max_steps=req.max_steps or settings.agent_max_steps,
        max_cost_usd=req.max_cost_usd or settings.agent_max_cost_usd,
        timeout_seconds=req.timeout_seconds or settings.agent_max_timeout_seconds,
    )
    pipeline = DeepResearchPipeline(
        limits=limits,
        human_approval_enabled=(
            req.human_approval
            if req.human_approval is not None
            else settings.agent_human_approval_enabled
        ),
    )
    try:
        out = await pipeline.run(req.query)
    except Exception as e:
        logger.exception("research_endpoint_error", error=str(e))
        raise HTTPException(status_code=500, detail="Research run failed")

    return ResearchResponse(
        query=out.query,
        answer=out.answer,
        citations=[
            {"source_id": c.source_id, "url": c.url,
             "title": c.title, "verified": c.verified}
            for c in out.citations
        ],
        tool_calls=[
            {"tool_name": t.tool_name, "success": t.success,
             "error": t.error, "latency_ms": t.latency_ms,
             "cost_usd": t.cost_usd}
            for t in out.tool_calls
        ],
        steps_taken=out.steps_taken,
        latency_seconds=out.latency_seconds,
        cost_usd=out.cost_usd,
        success=out.success,
        error=out.error,
        metadata=out.metadata,
    )


# ---------- 24/7 Daemon & Queue Endpoints ----------


@app.get("/api/v1/daemon/status", response_model=DaemonStatusOut)
async def daemon_status() -> DaemonStatusOut:
    data = await get_daemon().status()
    return DaemonStatusOut(**data)


@app.post("/api/v1/daemon/pause")
async def daemon_pause() -> Dict[str, Any]:
    d = get_daemon()
    d.pause()
    return {"paused": True}


@app.post("/api/v1/daemon/resume")
async def daemon_resume() -> Dict[str, Any]:
    d = get_daemon()
    d.resume()
    return {"paused": False}


@app.post("/api/v1/tasks", response_model=TaskOut)
async def enqueue_task(req: TaskEnqueueRequest) -> TaskOut:
    store = get_store()
    task = await store.enqueue_task(
        query=req.query,
        priority=req.priority,
        max_steps=req.max_steps,
        max_cost_usd=req.max_cost_usd,
        timeout_seconds=req.timeout_seconds,
    )
    if _daemon is not None:
        _daemon.notify()
    return TaskOut(**asdict(task))


@app.get("/api/v1/tasks", response_model=List[TaskOut])
async def list_tasks(
    status: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
) -> List[TaskOut]:
    tasks = await get_store().list_tasks(status=status, limit=limit)
    return [TaskOut(**asdict(t)) for t in tasks]


@app.get("/api/v1/tasks/{task_id}", response_model=TaskOut)
async def get_task(task_id: str) -> TaskOut:
    task = await get_store().get_task(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return TaskOut(**asdict(task))


@app.delete("/api/v1/tasks/{task_id}")
async def cancel_task(task_id: str) -> Dict[str, Any]:
    cancelled = await get_store().cancel_task(task_id)
    if not cancelled:
        raise HTTPException(
            status_code=404, detail="Pending task not found or already started"
        )
    return {"cancelled": True, "task_id": task_id}


@app.post("/api/v1/schedules", response_model=ScheduleOut)
async def create_schedule(req: ScheduleCreateRequest) -> ScheduleOut:
    sched = await get_store().add_schedule(
        name=req.name,
        query=req.query,
        interval_seconds=req.interval_seconds,
        max_steps=req.max_steps,
        max_cost_usd=req.max_cost_usd,
        run_immediately=req.run_immediately,
    )
    if _daemon is not None:
        _daemon.notify()
    return ScheduleOut(**asdict(sched))


@app.get("/api/v1/schedules", response_model=List[ScheduleOut])
async def list_schedules() -> List[ScheduleOut]:
    scheds = await get_store().list_schedules()
    return [ScheduleOut(**asdict(s)) for s in scheds]


@app.delete("/api/v1/schedules/{schedule_id}")
async def delete_schedule(schedule_id: str) -> Dict[str, Any]:
    deleted = await get_store().delete_schedule(schedule_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Schedule not found")
    return {"deleted": True, "schedule_id": schedule_id}


@app.get("/api/v1/reports")
async def list_reports() -> List[Dict[str, Any]]:
    settings = get_settings()
    rdir = Path(settings.daemon_reports_dir)
    if not rdir.exists():
        return []
    files = sorted(rdir.glob("*.md"), key=lambda p: p.stat().st_mtime, reverse=True)
    return [
        {"filename": f.name, "size_bytes": f.stat().st_size, "modified_at": f.stat().st_mtime}
        for f in files[:100]
    ]


@app.get("/api/v1/reports/{filename}", response_class=PlainTextResponse)
async def get_report(filename: str) -> str:
    settings = get_settings()
    safe_name = Path(filename).name
    target = Path(settings.daemon_reports_dir) / safe_name
    if not target.exists() or not target.is_file():
        raise HTTPException(status_code=404, detail="Report not found")
    return target.read_text(encoding="utf-8")
