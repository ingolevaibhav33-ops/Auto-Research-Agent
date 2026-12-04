"""Unit tests for LLM providers."""
import pytest
from typing import List, Dict, Any, Optional
from providers.llm.base import BaseLLMProvider, LLMMessage, LLMResponse


class MockLLMProvider(BaseLLMProvider):
    """Mock LLM provider for testing."""

    async def chat_completion(
        self,
        messages: List[LLMMessage],
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        **kwargs
    ) -> LLMResponse:
        return LLMResponse(
            content="Mock response",
            model=model or "mock-model",
            usage={"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
        )

    async def embed_text(self, text: str, model: Optional[str] = None) -> List[float]:
        # Return a dummy embedding of dimension 384
        return [0.1] * 384

    def get_default_model(self) -> str:
        return "mock-model"

    def get_default_embedding_model(self) -> str:
        return "mock-embedding-model"


@pytest.mark.asyncio
async def test_mock_llm_provider():
    """Test mock LLM provider."""
    provider = MockLLMProvider(config={})
    assert provider.get_default_model() == "mock-model"
    assert provider.get_default_embedding_model() == "mock-embedding-model"


@pytest.mark.asyncio
async def test_chat_completion():
    """Test chat completion."""
    provider = MockLLMProvider(config={})
    messages = [LLMMessage(role="user", content="Hello")]
    response = await provider.chat_completion(messages)
    assert response.content == "Mock response"
    assert response.model == "mock-model"
    assert response.usage is not None


@pytest.mark.asyncio
async def test_embed_text():
    """Test text embedding."""
    provider = MockLLMProvider(config={})
    embedding = await provider.embed_text("Hello world")
    assert len(embedding) == 384
    assert all(isinstance(x, float) for x in embedding)


def test_nvidia_provider_requires_api_key():
    """Test that NVIDIA provider requires API key."""
    from providers.llm.nvidia import NVIDIAProvider

    with pytest.raises(ValueError, match="NVIDIA_API_KEY is required"):
        NVIDIAProvider(config={})


def test_ollama_provider_initialization():
    """Test Ollama provider initialization."""
    from providers.llm.ollama import OllamaProvider

    provider = OllamaProvider(config={"base_url": "http://localhost:11434"})
    assert provider.base_url == "http://localhost:11434"
    assert provider.default_model == "llama3.1"
