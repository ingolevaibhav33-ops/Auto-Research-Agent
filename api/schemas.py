"""API request/response schemas."""
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ResearchRequest(BaseModel):
    """Request body for POST /api/v1/research."""

    query: str = Field(..., min_length=3, max_length=4000)
    max_steps: Optional[int] = Field(default=None, ge=1, le=50)
    max_cost_usd: Optional[float] = Field(default=None, gt=0, le=100)
    timeout_seconds: Optional[float] = Field(default=None, gt=0, le=7200)
    human_approval: Optional[bool] = None


class CitationOut(BaseModel):
    source_id: str
    url: Optional[str] = None
    title: Optional[str] = None
    verified: bool = False


class ToolCallOut(BaseModel):
    tool_name: str
    success: bool
    error: Optional[str] = None
    latency_ms: float = 0.0
    cost_usd: float = 0.0


class ResearchResponse(BaseModel):
    """Response body for a completed research run."""

    query: str
    answer: str
    citations: List[CitationOut] = []
    tool_calls: List[ToolCallOut] = []
    steps_taken: int = 0
    latency_seconds: float = 0.0
    cost_usd: float = 0.0
    success: bool = True
    error: Optional[str] = None
    metadata: Dict[str, Any] = {}


class HealthResponse(BaseModel):
    status: str
    version: str
    daemon_running: bool = False


class TaskEnqueueRequest(BaseModel):
    """Request body for POST /api/v1/tasks."""

    query: str = Field(..., min_length=3, max_length=4000)
    priority: int = Field(default=5, ge=1, le=10)
    max_steps: int = Field(default=25, ge=1, le=50)
    max_cost_usd: float = Field(default=2.0, gt=0, le=50)
    timeout_seconds: float = Field(default=1800.0, gt=10, le=7200)


class TaskOut(BaseModel):
    id: str
    query: str
    status: str
    priority: int
    depth: int = 0
    parent_task_id: Optional[str] = None
    schedule_id: Optional[str] = None
    max_steps: int
    max_cost_usd: float
    created_at: float
    started_at: Optional[float] = None
    completed_at: Optional[float] = None
    report_path: Optional[str] = None
    answer_preview: Optional[str] = None
    citations_count: int = 0
    cost_usd: float = 0.0
    steps_taken: int = 0
    error: Optional[str] = None
    retry_count: int = 0


class ScheduleCreateRequest(BaseModel):
    """Request body for POST /api/v1/schedules."""

    name: str = Field(..., min_length=2, max_length=120)
    query: str = Field(..., min_length=3, max_length=4000)
    interval_seconds: int = Field(default=3600, ge=60, le=604800)
    max_steps: int = Field(default=25, ge=1, le=50)
    max_cost_usd: float = Field(default=2.0, gt=0, le=50)
    run_immediately: bool = True


class ScheduleOut(BaseModel):
    id: str
    name: str
    query: str
    interval_seconds: int
    enabled: bool
    last_run_at: Optional[float] = None
    next_run_at: float
    max_steps: int
    max_cost_usd: float
    created_at: float


class DaemonStatusOut(BaseModel):
    running: bool
    paused: bool
    started_at: Optional[float] = None
    last_heartbeat: Optional[float] = None
    current_task_id: Optional[str] = None
    current_query: Optional[str] = None
    completed_in_session: int = 0
    failed_in_session: int = 0
    daily_budget_usd: float = 10.0
    daily_cost_usd: float = 0.0
    auto_follow_up: bool = True
    last_error: Optional[str] = None
    tasks: Dict[str, int] = {}
    active_schedules: int = 0
