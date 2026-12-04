"""End-to-end pipeline tests with mocked LLM and tools (no network)."""
import json
from typing import Any, Dict, List, Optional

import pytest

from memory.working import WorkingMemory
from orchestration.loop import LoopLimits
from providers.llm.base import LLMResponse
from researcher.pipeline import DeepResearchPipeline
from tools.base import BaseTool, ToolMetadata, ToolPermission, ToolResult
from tools.registry import ToolRegistry


# ---------- Mock LLM ----------

class MockLLM:
    """Routes responses based on which agent's system prompt is used."""

    def __init__(self, plan_subqueries=None, findings=None,
                 critique=None, report=None):
        self.plan_subqueries = plan_subqueries or [
            {"query": "sq1", "rationale": "r1", "priority": 1},
            {"query": "sq2", "rationale": "r2", "priority": 2},
        ]
        self.findings = findings or [
            {"text": "Finding one about robots", "source": 1,
             "confidence": 0.9},
            {"text": "Finding two about market", "source": 2,
             "confidence": 0.8},
        ]
        self.critique = critique or {
            "confidence": 0.8, "gaps": [], "follow_up_queries": [],
            "needs_more_research": False,
        }
        self.report = report or (
            "# Research Report\n\nThe market is growing [1]. "
            "Actuators are feasible [2].\n\n## Conclusion\nPromising."
        )
        self.calls = 0

    async def chat_completion(self, messages, temperature=0.7,
                              max_tokens=None, **kw):
        self.calls += 1
        system = messages[0].content if messages else ""
        if "research planning engine" in system:
            content = json.dumps({
                "strategy": "search and synthesize",
                "sub_queries": self.plan_subqueries,
            })
        elif "research analyst" in system:
            content = json.dumps({"findings": self.findings})
        elif "research critic" in system:
            content = json.dumps(self.critique)
        elif "research report writer" in system:
            content = self.report
        else:
            content = "{}"
        return LLMResponse(
            content=content, model="mock-llm",
            usage={"prompt_tokens": 100, "completion_tokens": 50},
        )


# ---------- Fake tools ----------

class FakeSearchTool(BaseTool):
    def get_metadata(self) -> ToolMetadata:
        return ToolMetadata(
            name="web_search", description="fake search",
            input_schema={"type": "object"},
            output_schema={"type": "object"},
            parameters={"query": str, "max_results": int},
            permissions={ToolPermission.READ_ONLY},
            timeout_seconds=5, max_retries=0,
        )

    def validate_params(self, params):
        return bool(params.get("query"))

    async def execute(self, params):
        return ToolResult(success=True, data={"results": [
            {"title": "T1", "url": "https://a.com/1", "snippet": "s1"},
            {"title": "T2", "url": "https://b.com/2", "snippet": "s2"},
        ]})


class FakeReaderTool(BaseTool):
    def get_metadata(self) -> ToolMetadata:
        return ToolMetadata(
            name="url_reader", description="fake reader",
            input_schema={"type": "object"},
            output_schema={"type": "object"},
            parameters={"url": str, "max_chars": int},
            permissions={ToolPermission.READ_ONLY},
            timeout_seconds=5, max_retries=0,
        )

    def validate_params(self, params):
        return bool(params.get("url"))

    async def execute(self, params):
        return ToolResult(success=True, data={
            "url": params["url"], "title": "Page",
            "text": "Some page content about robotics and markets. " * 20,
            "truncated": False,
        })


class FakeKnowledgeTool(BaseTool):
    def __init__(self):
        super().__init__()
        self.stored = []

    def get_metadata(self) -> ToolMetadata:
        return ToolMetadata(
            name="knowledge_store", description="fake knowledge",
            input_schema={"type": "object"},
            output_schema={"type": "object"},
            parameters={"action": str, "text": str, "query": str,
                        "metadata": dict, "k": int},
            permissions={ToolPermission.WRITE},
            timeout_seconds=5, max_retries=0,
        )

    def validate_params(self, params):
        return params.get("action") in ("store", "search", "count", "clear")

    async def execute(self, params):
        if params["action"] == "store":
            self.stored.append(params.get("text", ""))
            return ToolResult(success=True, data={"ids": ["id1"]})
        if params["action"] == "count":
            return ToolResult(success=True, data={"count": len(self.stored)})
        return ToolResult(success=True, data={"results": []})


def _pipeline(**kw):
    llm = kw.pop("llm", MockLLM())
    tools = ToolRegistry(tools=[
        FakeSearchTool(), FakeReaderTool(), FakeKnowledgeTool(),
    ])
    limits = kw.pop("limits", LoopLimits(max_steps=25, max_cost_usd=5.0,
                                         timeout_seconds=60))
    return DeepResearchPipeline(llm=llm, tools=tools, limits=limits, **kw), tools


@pytest.mark.asyncio
async def test_pipeline_happy_path():
    pipe, tools = _pipeline()
    out = await pipe.run("Research the Indian robotics market")
    assert out.success, out.error
    assert "Research Report" in out.answer
    assert len(out.citations) >= 1
    assert out.steps_taken > 0
    assert out.latency_seconds >= 0
    # tools were exercised
    names = {t.tool_name for t in out.tool_calls}
    assert "web_search" in names
    assert "url_reader" in names
    # findings were stored in knowledge tool
    kt = next(t for t in tools._tools.values()
              if t.metadata.name == "knowledge_store")
    assert len(kt.stored) > 0


@pytest.mark.asyncio
async def test_pipeline_max_steps_terminates():
    # tiny step budget -> should terminate early, not hang
    pipe, _ = _pipeline(limits=LoopLimits(max_steps=2, max_cost_usd=5.0,
                                          timeout_seconds=60))
    out = await pipe.run("Research something")
    # Either partial failure or completed-with-few-steps; must not hang
    assert out.steps_taken <= 5


@pytest.mark.asyncio
async def test_pipeline_cost_limit():
    pipe, _ = _pipeline(
        llm=MockLLM(),
        limits=LoopLimits(max_steps=25, max_cost_usd=0.0001,
                          timeout_seconds=60),
    )
    out = await pipe.run("Research cost test")
    assert out.cost_usd < 0.01  # stopped early


@pytest.mark.asyncio
async def test_pipeline_critic_followup():
    pipe, _ = _pipeline(
        llm=MockLLM(critique={
            "confidence": 0.4, "gaps": ["missing cons"],
            "follow_up_queries": ["robotics market risks"],
            "needs_more_research": True,
        })
    )
    out = await pipe.run("Research robotics")
    # follow-up query should have been executed (extra web_search calls)
    searches = [t for t in out.tool_calls if t.tool_name == "web_search"]
    assert len(searches) >= 3  # 2 plan + 1 follow-up
