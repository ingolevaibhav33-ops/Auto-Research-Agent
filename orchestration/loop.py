"""Bounded agentic execution loop.

Enforces the hard guarantees required of an autonomous agent:

- MAX_STEPS:    total tool invocations allowed per run
- MAX_COST:     accumulated USD budget (LLM tokens + tool costs)
- TIMEOUT:      wall-clock deadline for the whole run
- RETRY_LIMIT:  per-tool retry ceiling (delegated to tool.execute_with_retry)

Plus:
- human approval for tools flagged requires_approval
- graceful termination on limit breach (returns partial results)
- observation logging into WorkingMemory
"""
import time
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable, Dict, List, Optional

import structlog

from memory.working import Observation, WorkingMemory
from orchestration.errors import BudgetExceeded
from tools.base import BaseTool, ToolResult
from tools.registry import ToolRegistry

logger = structlog.get_logger(__name__)

# Rough USD per 1K tokens by model family substring. Conservative estimates;
# override via config for accuracy.
_MODEL_PRICING = {
    "gpt-4o-mini": {"in": 0.00015, "out": 0.0006},
    "gpt-4o": {"in": 0.0025, "out": 0.01},
    "gpt-4": {"in": 0.03, "out": 0.06},
    "gemini": {"in": 0.0001, "out": 0.0004},
    "llama": {"in": 0.0002, "out": 0.0006},
    "mistral": {"in": 0.0003, "out": 0.0009},
    "qwen": {"in": 0.0002, "out": 0.0006},
    "deepseek": {"in": 0.0003, "out": 0.0009},
    "gemma": {"in": 0.0001, "out": 0.0003},
    "default": {"in": 0.0005, "out": 0.0015},
}


def estimate_llm_cost(model: str, usage: Optional[Dict[str, int]]) -> float:
    """Estimate USD cost of an LLM call from token usage."""
    if not usage:
        return 0.0
    model_l = (model or "").lower()
    price = next(
        (v for k, v in _MODEL_PRICING.items() if k in model_l),
        _MODEL_PRICING["default"],
    )
    in_tok = usage.get("prompt_tokens", 0) or usage.get("input_tokens", 0)
    out_tok = usage.get("completion_tokens", 0) or usage.get("output_tokens", 0)
    return (in_tok / 1000) * price["in"] + (out_tok / 1000) * price["out"]


@dataclass
class LoopLimits:
    """Hard bounds for one agentic run."""

    max_steps: int = 10
    max_cost_usd: float = 2.0
    timeout_seconds: float = 1800.0
    max_retries: int = 3
    approval_timeout_seconds: float = 300.0


@dataclass
class Termination:
    """Why the loop stopped."""

    reason: str  # "completed" | "max_steps" | "max_cost" | "timeout" | "error" | "denied"
    detail: str = ""


ApprovalCallback = Callable[[str, Dict[str, Any]], Awaitable[bool]]


class AgenticLoop:
    """Executes tool calls under strict budgets with observation logging."""

    def __init__(
        self,
        registry: ToolRegistry,
        memory: WorkingMemory,
        limits: Optional[LoopLimits] = None,
        approval_callback: Optional[ApprovalCallback] = None,
        human_approval_enabled: bool = False,
    ):
        self.registry = registry
        self.memory = memory
        self.limits = limits or LoopLimits()
        self.approval_callback = approval_callback
        self.human_approval_enabled = human_approval_enabled

        self.steps_taken = 0
        self.cost_usd = 0.0
        self._deadline = time.monotonic() + self.limits.timeout_seconds
        self.termination: Optional[Termination] = None
        self.tool_log: List[Dict[str, Any]] = []

    # ---------- budget checks ----------

    def _check_budget(self) -> None:
        if time.monotonic() > self._deadline:
            raise BudgetExceeded(
                "timeout",
                f"exceeded {self.limits.timeout_seconds}s deadline",
            )
        if self.steps_taken >= self.limits.max_steps:
            raise BudgetExceeded(
                "max_steps",
                f"step limit {self.limits.max_steps} reached",
            )
        if self.cost_usd >= self.limits.max_cost_usd:
            raise BudgetExceeded(
                "max_cost",
                f"cost limit ${self.limits.max_cost_usd} reached",
            )

    def add_cost(self, amount: float, source: str = "") -> None:
        self.cost_usd += amount
        logger.debug("cost_added", amount=amount, total=self.cost_usd, source=source)

    def remaining_seconds(self) -> float:
        return max(0.0, self._deadline - time.monotonic())

    # ---------- approval ----------

    async def _request_approval(self, tool: BaseTool, params: Dict[str, Any]) -> bool:
        """Request human approval; returns True if granted."""
        if not self.human_approval_enabled:
            return True
        if self.approval_callback is None:
            logger.warning(
                "approval_required_no_callback",
                tool=tool.metadata.name,
                decision="denied",
            )
            return False
        try:
            import asyncio
            decision = await asyncio.wait_for(
                self.approval_callback(tool.metadata.name, params),
                timeout=self.limits.approval_timeout_seconds,
            )
            return bool(decision)
        except Exception as e:
            logger.error("approval_callback_failed", error=str(e))
            return False

    # ---------- tool execution ----------

    async def run_tool(
        self, name: str, params: Dict[str, Any], step_label: str = ""
    ) -> ToolResult:
        """Execute a tool under budget/approval/retry controls."""
        self._check_budget()

        tool = self.registry.get(name)
        if tool is None:
            return ToolResult(
                success=False,
                error=f"unknown tool: {name}",
                error_type="validation",
            )

        # Human approval gate
        if tool.requires_approval():
            granted = await self._request_approval(tool, params)
            if not granted:
                self.memory.add_observation(Observation(
                    kind="approval_denied",
                    content=f"Approval denied/timeout for tool '{name}'",
                    step=step_label,
                ))
                raise BudgetExceeded("denied", f"approval denied for {name}")

        self.steps_taken += 1
        start = time.monotonic()
        result = await tool.execute_with_retry(
            params,
            max_retries=self.limits.max_retries,
            timeout_seconds=min(
                tool.metadata.timeout_seconds, int(self.remaining_seconds()) or 1
            ),
        )
        latency_ms = (time.monotonic() - start) * 1000

        # Cost accounting
        tool_cost = tool.metadata.cost_per_call or 0.0
        if tool_cost:
            self.add_cost(tool_cost, source=name)

        self.tool_log.append({
            "tool": name,
            "step": step_label,
            "success": result.success,
            "latency_ms": round(latency_ms, 1),
            "cost_usd": tool_cost,
            "error": result.error,
        })
        self.memory.add_observation(Observation(
            kind="tool_call",
            content=f"{name}({'ok' if result.success else 'FAIL'}) "
                    f"{str(params)[:120]}",
            step=step_label,
            metadata={"latency_ms": latency_ms, "success": result.success},
        ))
        logger.info(
            "tool_executed",
            tool=name,
            success=result.success,
            steps=self.steps_taken,
            cost=self.cost_usd,
        )
        return result

    # ---------- llm cost tracking ----------

    def record_llm_usage(self, model: str, usage: Optional[Dict[str, int]]) -> None:
        cost = estimate_llm_cost(model, usage)
        if cost:
            self.add_cost(cost, source=f"llm:{model}")

    # ---------- termination ----------

    def finish(self, reason: str, detail: str = "") -> Termination:
        self.termination = Termination(reason=reason, detail=detail)
        logger.info(
            "loop_terminated",
            reason=reason,
            detail=detail,
            steps=self.steps_taken,
            cost=self.cost_usd,
        )
        return self.termination
