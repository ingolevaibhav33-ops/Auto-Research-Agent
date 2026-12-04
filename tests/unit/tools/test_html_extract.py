"""Tests for HTML text extraction."""
from tools.html_extract import html_to_text


def test_extracts_text_and_title():
    html = """<html><head><title>My Page</title>
    <style>body{color:red}</style></head>
    <body><nav>menu</nav>
    <h1>Hello</h1><p>First paragraph.</p>
    <p>Second paragraph.</p>
    <script>bad()</script></body></html>"""
    title, text = html_to_text(html)
    assert title == "My Page"
    assert "First paragraph." in text
    assert "Second paragraph." in text
    assert "bad()" not in text
    assert "menu" not in text  # nav stripped


def test_malformed_html_does_not_crash():
    title, text = html_to_text("<div><p>unclosed")
    assert "unclosed" in text
