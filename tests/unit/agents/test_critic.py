"""Tests for the critic agent."""
import json

import pytest

from agents.critic import CriticAgent
from providers.llm.base import LLMResponse


class MockLLM:
    def __init__(self, payload):
        self.payload = payload

    async def chat_completion(self, messages, **kw):
        return LLMResponse(content=json.dumps(self.payload),
                           model="mock", usage={})


@pytest.mark.asyncio
async def test_critic_detects_gaps():
    llm = MockLLM({
        "confidence": 0.4,
        "gaps": ["no cons perspective"],
        "follow_up_queries": ["risks of actuator manufacturing"],
        "needs_more_research": True,
    })
    critic = CriticAgent(llm=llm)
    res = await critic.execute({
        "query": "robotics?",
        "findings_summary": "some findings",
    })
    assert res.success
    c = res.data["critique"]
    assert c["needs_more_research"] is True
    assert len(c["follow_up_queries"]) == 1


@pytest.mark.asyncio
async def test_critic_llm_failure_is_nonfatal():
    class FailLLM:
        async def chat_completion(self, messages, **kw):
            raise RuntimeError("llm down")
    critic = CriticAgent(llm=FailLLM())
    res = await critic.execute({"query": "q", "findings_summary": "f"})
    assert res.success  # degraded but not failed
    assert res.data["critique"]["needs_more_research"] is False
