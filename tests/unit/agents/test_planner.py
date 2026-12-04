"""Tests for the research planner."""
import json

import pytest

from agents.planner import ResearchPlanner, SubQuery
from providers.llm.base import LLMResponse


class MockLLM:
    def __init__(self, response_json):
        self.response_json = response_json

    async def chat_completion(self, messages, **kw):
        return LLMResponse(content=json.dumps(self.response_json),
                           model="mock", usage={})


@pytest.mark.asyncio
async def test_planner_parses_plan():
    llm = MockLLM({
        "strategy": "two angles",
        "sub_queries": [
            {"query": "market size robotics India", "rationale": "size",
             "priority": 1, "source_hints": ["news"]},
            {"query": "actuator manufacturing feasibility", "rationale": "tech",
             "priority": 2},
        ],
    })
    planner = ResearchPlanner(llm=llm)
    res = await planner.execute({"query": "robotics market?"})
    assert res.success
    plan = res.data["plan"]
    assert len(plan.sub_queries) == 2
    assert plan.sub_queries[0].query == "market size robotics India"
    assert plan.strategy == "two angles"


@pytest.mark.asyncio
async def test_planner_fallback_on_bad_json():
    class BadLLM:
        async def chat_completion(self, messages, **kw):
            return LLMResponse(content="not json at all", model="m", usage={})
    planner = ResearchPlanner(llm=BadLLM())
    res = await planner.execute({"query": "test query"})
    assert res.success
    plan = res.data["plan"]
    assert len(plan.sub_queries) == 1  # fallback to direct query
    assert plan.sub_queries[0].query == "test query"
