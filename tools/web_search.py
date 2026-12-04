"""Web search tool — DuckDuckGo HTML endpoint (no API key required).

Falls back gracefully on network errors; results are retryable.
"""
import re
from typing import Any, Dict, List
from urllib.parse import quote_plus

import httpx
import structlog

from tools.base import BaseTool, ToolMetadata, ToolPermission, ToolResult, ToolErrorType
from tools.html_extract import html_to_text

logger = structlog.get_logger(__name__)

_DDG_URL = "https://html.duckduckgo.com/html/"
_RESULT_RE = re.compile(
    r'class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', re.DOTALL
)
_SNIPPET_RE = re.compile(
    r'class="result__snippet"[^>]*>(.*?)</a>', re.DOTALL
)


def _strip_tags(s: str) -> str:
    return re.sub(r"<[^>]+>", "", s).strip()


class WebSearchTool(BaseTool):
    """Search the web via DuckDuckGo's HTML interface."""

    def __init__(self, config: Dict[str, Any] = None):
        super().__init__(config)
        self.client = httpx.AsyncClient(
            timeout=20.0,
            headers={"User-Agent": "ResearchAgent/0.1 (+https://localhost)"},
            follow_redirects=True,
        )

    def get_metadata(self) -> ToolMetadata:
        return ToolMetadata(
            name="web_search",
            description="Search the web and return titles, URLs, and snippets.",
            input_schema={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search query"},
                    "max_results": {
                        "type": "integer",
                        "default": 5,
                        "minimum": 1,
                        "maximum": 10,
                    },
                },
                "required": ["query"],
            },
            output_schema={
                "type": "object",
                "properties": {
                    "results": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "title": {"type": "string"},
                                "url": {"type": "string"},
                                "snippet": {"type": "string"},
                            },
                        },
                    }
                },
            },
            parameters={"query": str, "max_results": int},
            permissions={ToolPermission.NETWORK, ToolPermission.READ_ONLY},
            timeout_seconds=30,
            max_retries=2,
            rate_limit_per_minute=30,
        )

    def validate_params(self, params: Dict[str, Any]) -> bool:
        return isinstance(params.get("query"), str) and bool(params["query"].strip())

    async def execute(self, params: Dict[str, Any]) -> ToolResult:
        query = params["query"].strip()
        max_results = min(int(params.get("max_results", 5)), 10)
        try:
            resp = await self.client.post(
                _DDG_URL,
                data={"q": query},
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )
            resp.raise_for_status()
        except httpx.HTTPStatusError as e:
            return ToolResult(
                success=False,
                error=f"Search API returned {e.response.status_code}",
                error_type=ToolErrorType.EXTERNAL_API,
                retryable=e.response.status_code >= 500,
            )
        except httpx.HTTPError as e:
            return ToolResult(
                success=False,
                error=f"Search request failed: {type(e).__name__}",
                error_type=ToolErrorType.EXTERNAL_API,
                retryable=True,
            )

        html = resp.text
        links = _RESULT_RE.findall(html)
        snippets = _SNIPPET_RE.findall(html)

        results: List[Dict[str, str]] = []
        for i, (href, title_html) in enumerate(links[:max_results]):
            url = href
            # DDG wraps URLs in a redirect; extract uddg param if present
            m = re.search(r"uddg=([^&]+)", href)
            if m:
                from urllib.parse import unquote
                url = unquote(m.group(1))
            snippet = _strip_tags(snippets[i]) if i < len(snippets) else ""
            results.append(
                {
                    "title": _strip_tags(title_html),
                    "url": url,
                    "snippet": snippet,
                }
            )

        logger.info("web_search_done", query=query[:80], results=len(results))
        return ToolResult(success=True, data={"results": results, "query": query})

    async def close(self):
        await self.client.aclose()
