"""Unit tests for OpenAI and Gemini LLM providers."""
from unittest.mock import AsyncMock, MagicMock

import pytest

from providers.llm.base import LLMMessage
from providers.llm.gemini import GeminiProvider
from providers.llm.openai import OpenAIProvider


def test_openai_provider_requires_key():
    with pytest.raises(ValueError, match="OPENAI_API_KEY"):
        OpenAIProvider({})


def test_gemini_provider_requires_key():
    with pytest.raises(ValueError, match="GEMINI_API_KEY"):
        GeminiProvider({})


@pytest.mark.asyncio
async def test_openai_chat_completion():
    provider = OpenAIProvider({"api_key": "sk-test", "model": "gpt-4o-mini"})
    mock_resp = MagicMock()
    mock_resp.raise_for_status = MagicMock()
    mock_resp.json.return_value = {
        "model": "gpt-4o-mini",
        "choices": [{"message": {"content": "hello world"}, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 5, "completion_tokens": 2},
    }
    provider.client = MagicMock()
    provider.client.post = AsyncMock(return_value=mock_resp)

    out = await provider.chat_completion([LLMMessage(role="user", content="hi")])
    assert out.content == "hello world"
    assert out.model == "gpt-4o-mini"
    assert out.usage["prompt_tokens"] == 5


@pytest.mark.asyncio
async def test_gemini_chat_completion():
    provider = GeminiProvider({"api_key": "gk-test", "model": "gemini-2.5-flash"})
    mock_resp = MagicMock()
    mock_resp.raise_for_status = MagicMock()
    mock_resp.json.return_value = {
        "candidates": [
            {"content": {"parts": [{"text": "gemini reply"}]}, "finishReason": "STOP"}
        ],
        "usageMetadata": {"promptTokenCount": 4, "candidatesTokenCount": 3, "totalTokenCount": 7},
    }
    provider.client = MagicMock()
    provider.client.post = AsyncMock(return_value=mock_resp)

    out = await provider.chat_completion(
        [
            LLMMessage(role="system", content="Be concise"),
            LLMMessage(role="user", content="hi"),
        ]
    )
    assert out.content == "gemini reply"
    assert out.usage["total_tokens"] == 7
