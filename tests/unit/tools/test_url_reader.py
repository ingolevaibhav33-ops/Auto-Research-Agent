"""Tests for URL reader validation (no network)."""
from tools.url_reader import UrlReaderTool


def test_validate_params():
    t = UrlReaderTool()
    assert t.validate_params({"url": "https://example.com"})
    assert t.validate_params({"url": "http://example.com/page"})
    assert not t.validate_params({"url": "ftp://example.com"})
    assert not t.validate_params({"url": ""})
    assert not t.validate_params({})


def test_metadata_complete():
    t = UrlReaderTool()
    md = t.get_metadata()
    assert md.name == "url_reader"
    assert md.timeout_seconds > 0
