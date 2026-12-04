"""Tests for working memory."""
from memory.working import Observation, WorkingMemory


def test_add_and_get_observations():
    m = WorkingMemory()
    m.add_observation(Observation(kind="search", content="hello"))
    m.add_observation(Observation(kind="findings", content="world"))
    assert len(m.observations) == 2
    assert len(m.get_observations("search")) == 1


def test_sources_registry():
    m = WorkingMemory()
    rec = m.add_source("https://example.com/a", title="A", snippet="snip")
    assert rec.domain == "example.com"
    assert m.sources[rec.id].url == "https://example.com/a"


def test_findings_and_prune():
    m = WorkingMemory(max_tokens=10, max_history=100)
    for i in range(20):
        m.add_observation(Observation(kind="x", content="y" * 100))
    assert len(m.observations) <= 2  # pruned to budget
