"""Tests for the report generator."""
import pytest

from agents.reporter import ReportGenerator
from memory.working import WorkingMemory
from providers.llm.base import LLMResponse


class MockLLM:
    def __init__(self, report_text):
        self.report_text = report_text

    async def chat_completion(self, messages, **kw):
        return LLMResponse(content=self.report_text, model="mock", usage={})


@pytest.mark.asyncio
async def test_reporter_generates_citations():
    mem = WorkingMemory()
    s1 = mem.add_source("https://a.com", title="Source A")
    s2 = mem.add_source("https://b.com", title="Source B")
    mem.add_finding("Robots growing [src:%s]" % s1.id, s1.id)
    mem.add_finding("Market feasible [src:%s]" % s2.id, s2.id)

    llm = MockLLM("Report body citing [1] and [2].")
    reporter = ReportGenerator(llm=llm, memory=mem)
    res = await reporter.execute({"query": "robotics market?"})
    assert res.success
    assert "Report body" in res.data["report"]
    # citations include sources referenced or used in findings
    assert len(res.data["citations"]) >= 1
