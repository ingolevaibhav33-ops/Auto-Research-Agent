"""OpenAI-compatible LLM provider."""
from typing import Any, Dict, List, Optional

import httpx
import structlog

from providers.llm.base import BaseLLMProvider, LLMMessage, LLMResponse

logger = structlog.get_logger(__name__)


class OpenAIProvider(BaseLLMProvider):
    """OpenAI (and OpenAI-compatible) provider using REST API via httpx."""

    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.api_key = config.get("api_key")
        if not self.api_key:
            raise ValueError(
                "OPENAI_API_KEY is required for OpenAI provider."
            )
        self.base_url = (
            config.get("base_url") or "https://api.openai.com/v1"
        ).rstrip("/")
        self.default_model = config.get("model") or "gpt-4o-mini"
        self.default_embedding_model = (
            config.get("embedding_model") or "text-embedding-3-small"
        )
        self.client = httpx.AsyncClient(
            base_url=self.base_url,
            headers={"Authorization": f"Bearer {self.api_key}"},
            timeout=60.0,
        )

    async def chat_completion(
        self,
        messages: List[LLMMessage],
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        **kwargs: Any,
    ) -> LLMResponse:
        model = model or self.default_model
        api_messages = [
            {"role": msg.role, "content": msg.content} for msg in messages
        ]
        payload: Dict[str, Any] = {
            "model": model,
            "messages": api_messages,
            "temperature": temperature,
        }
        if max_tokens:
            payload["max_tokens"] = max_tokens
        payload.update(kwargs)

        try:
            logger.info(
                "openai_chat_completion",
                model=model,
                message_count=len(messages),
            )
            response = await self.client.post("/chat/completions", json=payload)
            response.raise_for_status()
            data = response.json()
            choice = data["choices"][0]
            return LLMResponse(
                content=choice["message"]["content"] or "",
                model=data.get("model", model),
                usage=data.get("usage"),
                finish_reason=choice.get("finish_reason"),
            )
        except httpx.HTTPStatusError as e:
            logger.error(
                "openai_api_error",
                status_code=e.response.status_code,
                error=str(e),
            )
            raise RuntimeError(
                f"OpenAI API error: {e.response.status_code} - {e.response.text}"
            ) from e
        except Exception as e:
            logger.error("openai_completion_error", error=str(e))
            raise RuntimeError(f"OpenAI completion failed: {str(e)}") from e

    async def embed_text(
        self, text: str, model: Optional[str] = None
    ) -> List[float]:
        model = model or self.default_embedding_model
        try:
            response = await self.client.post(
                "/embeddings",
                json={"model": model, "input": text},
            )
            response.raise_for_status()
            data = response.json()
            return data["data"][0]["embedding"]
        except httpx.HTTPStatusError as e:
            raise RuntimeError(
                f"OpenAI embedding error: {e.response.status_code} - {e.response.text}"
            ) from e
        except Exception as e:
            raise RuntimeError(f"OpenAI embedding failed: {str(e)}") from e

    def get_default_model(self) -> str:
        return self.default_model

    def get_default_embedding_model(self) -> str:
        return self.default_embedding_model

    async def close(self) -> None:
        await self.client.aclose()
