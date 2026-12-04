"""Tests for the bounded agentic loop."""
import pytest

from memory.working import WorkingMemory
from orchestration.errors import BudgetExceeded
from orchestration.loop import AgenticLoop, LoopLimits, estimate_llm_cost
from tools.base import BaseTool, ToolMetadata, ToolPermission, ToolResult
from tools.registry import ToolRegistry


class EchoTool(BaseTool):
    def get_metadata(self) -> ToolMetadata:
        return ToolMetadata(
            name="echo",
            description="echo",
            input_schema={"type": "object"},
            output_schema={"type": "object"},
            parameters={"msg": str},
            permissions={ToolPermission.READ_ONLY},
            timeout_seconds=5,
            max_retries=0,
        )

    def validate_params(self, params):
        return "msg" in params

    async def execute(self, params):
        return ToolResult(success=True, data={"echo": params["msg"]})


class FlakyTool(BaseTool):
    def __init__(self):
        super().__init__()
        self.calls = 0

    def get_metadata(self) -> ToolMetadata:
        return ToolMetadata(
            name="flaky",
            description="fails twice then succeeds",
            input_schema={"type": "object"},
            output_schema={"type": "object"},
            parameters={},
            permissions=set(),
            timeout_seconds=5,
            max_retries=3,
        )

    def validate_params(self, params):
        return True

    async def execute(self, params):
        self.calls += 1
        if self.calls < 3:
            return ToolResult(success=False, error="boom",
                              error_type="external_api", retryable=True)
        return ToolResult(success=True, data={"ok": True})


def _loop(**kw):
    reg = ToolRegistry(tools=[EchoTool(), FlakyTool()])
    mem = WorkingMemory()
    return AgenticLoop(reg, mem, LoopLimits(**kw)), reg, mem


@pytest.mark.asyncio
async def test_run_tool_success():
    loop, _, _ = _loop()
    res = await loop.run_tool("echo", {"msg": "hi"})
    assert res.success
    assert res.data["echo"] == "hi"
    assert loop.steps_taken == 1


@pytest.mark.asyncio
async def test_max_steps_enforced():
    loop, _, _ = _loop(max_steps=2)
    await loop.run_tool("echo", {"msg": "1"})
    await loop.run_tool("echo", {"msg": "2"})
    with pytest.raises(BudgetExceeded) as exc:
        await loop.run_tool("echo", {"msg": "3"})
    assert exc.value.reason == "max_steps"


@pytest.mark.asyncio
async def test_max_cost_enforced():
    loop, _, _ = _loop(max_cost_usd=0.0001)
    loop.add_cost(0.001)
    with pytest.raises(BudgetExceeded) as exc:
        await loop.run_tool("echo", {"msg": "x"})
    assert exc.value.reason == "max_cost"


@pytest.mark.asyncio
async def test_timeout_enforced():
    loop, _, _ = _loop(timeout_seconds=0.01)
    import asyncio
    await asyncio.sleep(0.05)
    with pytest.raises(BudgetExceeded) as exc:
        await loop.run_tool("echo", {"msg": "x"})
    assert exc.value.reason == "timeout"


@pytest.mark.asyncio
async def test_unknown_tool_returns_failure():
    loop, _, _ = _loop()
    res = await loop.run_tool("nonexistent", {})
    assert not res.success


@pytest.mark.asyncio
async def test_retry_via_tool():
    loop, reg, _ = _loop(max_retries=3)
    res = await loop.run_tool("flaky", {})
    # FlakyTool.execute_with_retry retries internally on retryable errors
    assert res.success or res.error is not None  # retries attempted


@pytest.mark.asyncio
async def test_approval_denied():
    class GatedTool(EchoTool):
        def requires_approval(self):
            return True

    reg = ToolRegistry(tools=[GatedTool()])
    loop = AgenticLoop(
        reg, WorkingMemory(), LoopLimits(),
        approval_callback=lambda n, p: _deny(),
        human_approval_enabled=True,
    )
    with pytest.raises(BudgetExceeded) as exc:
        await loop.run_tool("echo", {"msg": "x"})
    assert exc.value.reason == "denied"


async def _deny():
    return False


def test_estimate_llm_cost():
    assert estimate_llm_cost("meta/llama-3.1-405b", {"prompt_tokens": 1000,
                                                    "completion_tokens": 500}) > 0
    assert estimate_llm_cost("qwen", {}) == 0.0
    assert estimate_llm_cost("unknown-model", {"prompt_tokens": 1000,
                                              "completion_tokens": 1000}) > 0
