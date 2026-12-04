"""Unit tests for the base tool."""
import pytest
from typing import Dict, Any
from tools.base import BaseTool, ToolMetadata, ToolResult


class DummyTool(BaseTool):
    """Dummy tool for testing."""

    def get_metadata(self) -> ToolMetadata:
        return ToolMetadata(
            name="dummy",
            description="A dummy tool for testing",
            input_schema={
                "type": "object",
                "properties": {"query": {"type": "string"}},
                "required": ["query"],
            },
            output_schema={
                "type": "object",
                "properties": {"result": {"type": "string"}},
            },
            parameters={"query": str},
            timeout_seconds=30,
        )

    def validate_params(self, params: Dict[str, Any]) -> bool:
        return "query" in params

    async def execute(self, params: Dict[str, Any]) -> ToolResult:
        return ToolResult(
            success=True,
            data={"result": f"Processed: {params['query']}"},
        )


@pytest.mark.asyncio
async def test_base_tool_initialization():
    """Test that base tool initializes correctly."""
    tool = DummyTool()
    assert tool.metadata.name == "dummy"
    assert tool.config == {}


@pytest.mark.asyncio
async def test_base_tool_with_config():
    """Test that base tool accepts configuration."""
    config = {"api_key": "test"}
    tool = DummyTool(config)
    assert tool.get_config("api_key") == "test"


@pytest.mark.asyncio
async def test_base_tool_validate_params_valid():
    """Test parameter validation with valid params."""
    tool = DummyTool()
    assert tool.validate_params({"query": "test"}) is True


@pytest.mark.asyncio
async def test_base_tool_validate_params_invalid():
    """Test parameter validation with invalid params."""
    tool = DummyTool()
    assert tool.validate_params({"invalid": "test"}) is False


@pytest.mark.asyncio
async def test_base_tool_execute_success():
    """Test successful tool execution."""
    tool = DummyTool()
    result = await tool.execute({"query": "test"})
    assert result.success is True
    assert result.data == {"result": "Processed: test"}


@pytest.mark.asyncio
async def test_base_tool_execute_with_retry_success():
    """Test tool execution with retry on success."""
    tool = DummyTool()
    result = await tool.execute_with_retry({"query": "test"})
    assert result.success is True


@pytest.mark.asyncio
async def test_base_tool_execute_with_retry_invalid_params():
    """Test tool execution with retry on invalid params."""
    tool = DummyTool()
    result = await tool.execute_with_retry({"invalid": "test"})
    assert result.success is False
    assert "validation failed" in result.error
