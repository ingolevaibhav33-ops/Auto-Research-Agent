"""Tests for web search param validation (no network)."""
from tools.web_search import WebSearchTool


def test_validate_params():
    t = WebSearchTool()
    assert t.validate_params({"query": "test"})
    assert not t.validate_params({"query": ""})
    assert not t.validate_params({})


def test_metadata_complete():
    t = WebSearchTool()
    md = t.get_metadata()
    assert md.name == "web_search"
    assert md.input_schema["required"] == ["query"]
    assert md.timeout_seconds > 0
    assert md.max_retries >= 0
