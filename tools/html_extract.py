"""Lightweight HTML-to-text extraction using stdlib only.

Strips scripts, styles, nav, and boilerplate; preserves paragraph structure.
"""
import re
from html.parser import HTMLParser
from typing import List


_SKIP_TAGS = {
    "script", "style", "noscript", "iframe", "svg", "form", "nav",
    "footer", "header", "aside", "button", "select", "textarea",
}
_BLOCK_TAGS = {"p", "div", "br", "li", "ul", "ol", "h1", "h2", "h3",
               "h4", "h5", "h6", "tr", "table", "section", "article"}


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._skip_depth = 0
        self._parts: List[str] = []
        self.title_parts: List[str] = []
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag == "title":
            self._in_title = True
        if tag in _SKIP_TAGS:
            self._skip_depth += 1
        elif tag in _BLOCK_TAGS and self._skip_depth == 0:
            self._parts.append("\n")

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag == "title":
            self._in_title = False
        if tag in _SKIP_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1
        elif tag in _BLOCK_TAGS and self._skip_depth == 0:
            self._parts.append("\n")

    def handle_data(self, data):
        if self._in_title:
            self.title_parts.append(data)
        if self._skip_depth == 0 and data.strip():
            self._parts.append(data)

    def text(self) -> str:
        raw = "".join(self._parts)
        # collapse whitespace per line, drop empties
        lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in raw.splitlines()]
        return "\n".join(ln for ln in lines if ln)

    def title(self) -> str:
        return re.sub(r"\s+", " ", "".join(self.title_parts)).strip()


def html_to_text(html: str) -> tuple:
    """Return (title, text) extracted from an HTML document."""
    parser = _TextExtractor()
    try:
        parser.feed(html)
    except Exception:
        # Malformed HTML: return whatever was collected
        pass
    return parser.title(), parser.text()
