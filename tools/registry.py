"""Tool registry — name -> tool instance mapping for the agent loop."""
from typing import Any, Dict, List, Optional

import structlog

from tools.base import BaseTool
from tools.calculator import CalculatorTool
from tools.knowledge import KnowledgeTool
from tools.url_reader import UrlReaderTool
from tools.web_search import WebSearchTool

logger = structlog.get_logger(__name__)


class ToolRegistry:
    """Central registry of available tools."""

    def __init__(self, tools: Optional[List[BaseTool]] = None):
        self._tools: Dict[str, BaseTool] = {}
        for tool in tools or []:
            self.register(tool)

    def register(self, tool: BaseTool) -> None:
        self._tools[tool.metadata.name] = tool
        logger.info("tool_registered", tool=tool.metadata.name)

    def get(self, name: str) -> Optional[BaseTool]:
        return self._tools.get(name)

    def names(self) -> List[str]:
        return list(self._tools.keys())

    def specs(self) -> List[Dict[str, Any]]:
        """Tool specs for LLM prompt / approval display."""
        return [t.to_dict() for t in self._tools.values()]

    async def close_all(self) -> None:
        for tool in self._tools.values():
            close = getattr(tool, "close", None)
            if close:
                try:
                    await close()
                except Exception:
                    pass


def default_registry() -> ToolRegistry:
    """Registry with the standard research toolset."""
    return ToolRegistry(
        tools=[
            WebSearchTool(),
            UrlReaderTool(),
            KnowledgeTool(),
            CalculatorTool(),
        ]
    )
