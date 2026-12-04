"""Unit tests for the base agent."""
import pytest
from typing import Dict, Any
from agents.base import BaseAgent, AgentCapabilities, AgentResult


class DummyAgent(BaseAgent):
    """Dummy agent for testing."""

    def get_capabilities(self) -> AgentCapabilities:
        return AgentCapabilities(
            name="dummy",
            description="A dummy agent for testing",
            input_types=["text"],
            output_types=["text"],
        )

    def validate_input(self, input_data: Dict[str, Any]) -> bool:
        return "query" in input_data

    async def execute(self, input_data: Dict[str, Any]) -> AgentResult:
        return AgentResult(
            success=True,
            data={"result": f"Processed: {input_data['query']}"},
        )


@pytest.mark.asyncio
async def test_base_agent_initialization():
    """Test that base agent initializes correctly."""
    agent = DummyAgent()
    assert agent.capabilities.name == "dummy"
    assert agent.config == {}


@pytest.mark.asyncio
async def test_base_agent_with_config():
    """Test that base agent accepts configuration."""
    config = {"timeout": 100}
    agent = DummyAgent(config)
    assert agent.get_config("timeout") == 100


@pytest.mark.asyncio
async def test_base_agent_validate_input_valid():
    """Test input validation with valid input."""
    agent = DummyAgent()
    assert agent.validate_input({"query": "test"}) is True


@pytest.mark.asyncio
async def test_base_agent_validate_input_invalid():
    """Test input validation with invalid input."""
    agent = DummyAgent()
    assert agent.validate_input({"invalid": "test"}) is False


@pytest.mark.asyncio
async def test_base_agent_execute_success():
    """Test successful agent execution."""
    agent = DummyAgent()
    result = await agent.execute({"query": "test"})
    assert result.success is True
    assert result.data == {"result": "Processed: test"}


@pytest.mark.asyncio
async def test_base_agent_execute_with_retry_success():
    """Test agent execution with retry on success."""
    agent = DummyAgent()
    result = await agent.execute_with_retry({"query": "test"})
    assert result.success is True


@pytest.mark.asyncio
async def test_base_agent_execute_with_retry_invalid_input():
    """Test agent execution with retry on invalid input."""
    agent = DummyAgent()
    result = await agent.execute_with_retry({"invalid": "test"})
    assert result.success is False
    assert "validation failed" in result.error
