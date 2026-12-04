"""URL reader tool — fetches a page and extracts readable text."""
from typing import Any, Dict
from urllib.parse import urlparse

import httpx
import structlog

from tools.base import BaseTool, ToolMetadata, ToolPermission, ToolResult, ToolErrorType
from tools.html_extract import html_to_text

logger = structlog.get_logger(__name__)

_MAX_CHARS = 12000
_ALLOWED_SCHEMES = {"http", "https"}


class UrlReaderTool(BaseTool):
    """Fetch a URL and return extracted text content."""

    def __init__(self, config: Dict[str, Any] = None):
        super().__init__(config)
        self.client = httpx.AsyncClient(
            timeout=25.0,
            follow_redirects=True,
            headers={"User-Agent": "ResearchAgent/0.1"},
        )

    def get_metadata(self) -> ToolMetadata:
        return ToolMetadata(
            name="url_reader",
            description="Fetch a web page and extract its main text content.",
            input_schema={
                "type": "object",
                "properties": {
                    "url": {"type": "string", "description": "URL to fetch"},
                    "max_chars": {
                        "type": "integer",
                        "default": 12000,
                        "maximum": 30000,
                    },
                },
                "required": ["url"],
            },
            output_schema={
                "type": "object",
                "properties": {
                    "url": {"type": "string"},
                    "title": {"type": "string"},
                    "text": {"type": "string"},
                    "truncated": {"type": "boolean"},
                    "content_type": {"type": "string"},
                },
            },
            parameters={"url": str, "max_chars": int},
            permissions={ToolPermission.NETWORK, ToolPermission.READ_ONLY},
            timeout_seconds=35,
            max_retries=2,
            rate_limit_per_minute=60,
        )

    def validate_params(self, params: Dict[str, Any]) -> bool:
        url = params.get("url", "")
        if not isinstance(url, str) or not url.strip():
            return False
        scheme = urlparse(url.strip()).scheme.lower()
        return scheme in _ALLOWED_SCHEMES

    async def execute(self, params: Dict[str, Any]) -> ToolResult:
        url = params["url"].strip()
        max_chars = min(int(params.get("max_chars", _MAX_CHARS)), 30000)

        try:
            resp = await self.client.get(url)
            resp.raise_for_status()
        except httpx.HTTPStatusError as e:
            code = e.response.status_code
            return ToolResult(
                success=False,
                error=f"URL returned HTTP {code}",
                error_type=ToolErrorType.EXTERNAL_API,
                retryable=code in (429, 500, 502, 503, 504),
            )
        except httpx.HTTPError as e:
            return ToolResult(
                success=False,
                error=f"Fetch failed: {type(e).__name__}",
                error_type=ToolErrorType.EXTERNAL_API,
                retryable=True,
            )

        content_type = resp.headers.get("content-type", "")
        body = resp.text

        if "html" in content_type or body.lstrip().startswith("<"):
            title, text = html_to_text(body)
        else:
            # Plain text / markdown / JSON-ish content
            title = ""
            text = body

        text = text.strip()
        truncated = len(text) > max_chars
        if truncated:
            text = text[:max_chars]

        if len(text) < 50:
            return ToolResult(
                success=False,
                error="Page yielded too little readable text",
                error_type=ToolErrorType.INTERNAL,
                retryable=False,
                data={"url": url, "title": title},
            )

        logger.info(
            "url_read_done",
            url=url[:100],
            chars=len(text),
            truncated=truncated,
        )
        return ToolResult(
            success=True,
            data={
                "url": str(resp.url),
                "title": title or url,
                "text": text,
                "truncated": truncated,
                "content_type": content_type,
            },
        )

    async def close(self):
        await self.client.aclose()
