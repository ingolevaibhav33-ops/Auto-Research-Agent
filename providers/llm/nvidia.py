"""NVIDIA NIM LLM provider (OpenAI-compatible)."""
from typing import Optional, Dict, Any, List
import httpx
import structlog

from providers.llm.base import BaseLLMProvider, LLMMessage, LLMResponse

logger = structlog.get_logger(__name__)


class NVIDIAProvider(BaseLLMProvider):
    """NVIDIA NIM provider using OpenAI-compatible API."""

    def __init__(self, config: Dict[str, Any]):
        """Initialize NVIDIA provider.

        Args:
            config: Configuration with api_key, base_url, model
        """
        super().__init__(config)
        self.api_key = config.get("api_key")
        if not self.api_key:
            raise ValueError(
                "NVIDIA_API_KEY is required for NVIDIA provider. "
                "Get one from https://build.nvidia.com/"
            )
        self.base_url = config.get(
            "base_url", "https://integrate.api.nvidia.com/v1"
        )
        self.default_model = config.get("model", "meta/llama-3.1-405b-instruct")
        self.default_embedding_model = config.get(
            "embedding_model", "nvidia/nv-embedqa-e5-v5"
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
        **kwargs
    ) -> LLMResponse:
        """Generate a chat completion using NVIDIA NIM.

        Args:
            messages: List of conversation messages
            model: Model name (optional)
            temperature: Sampling temperature
            max_tokens: Maximum tokens to generate
            **kwargs: Additional parameters

        Returns:
            LLMResponse with generated content
        """
        model = model or self.default_model

        # Convert LLMMessage to API format
        api_messages = [
            {"role": msg.role, "content": msg.content} for msg in messages
        ]

        payload = {
            "model": model,
            "messages": api_messages,
            "temperature": temperature,
        }

        if max_tokens:
            payload["max_tokens"] = max_tokens

        # Add any additional kwargs
        payload.update(kwargs)

        try:
            logger.info(
                "nvidia_chat_completion",
                model=model,
                message_count=len(messages),
            )

            response = await self.client.post("/chat/completions", json=payload)
            response.raise_for_status()

            data = response.json()
            choice = data["choices"][0]

            return LLMResponse(
                content=choice["message"]["content"],
                model=data["model"],
                usage=data.get("usage"),
                finish_reason=choice.get("finish_reason"),
            )

        except httpx.HTTPStatusError as e:
            logger.error(
                "nvidia_api_error",
                status_code=e.response.status_code,
                error=str(e),
            )
            raise RuntimeError(
                f"NVIDIA API error: {e.response.status_code} - {e.response.text}"
            ) from e
        except Exception as e:
            logger.error("nvidia_completion_error", error=str(e))
            raise RuntimeError(f"NVIDIA completion failed: {str(e)}") from e

    async def embed_text(self, text: str, model: Optional[str] = None) -> List[float]:
        """Generate embeddings using NVIDIA embedding model.

        Args:
            text: Text to embed
            model: Embedding model name (optional)

        Returns:
            List of float values
        """
        model = model or self.default_embedding_model

        try:
            logger.info("nvidia_embedding", model=model, text_length=len(text))

            response = await self.client.post(
                "/embeddings",
                json={
                    "model": model,
                    "input": text,
                    "input_type": "query",
                    "truncation": "NONE",
                },
            )
            response.raise_for_status()

            data = response.json()
            return data["data"][0]["embedding"]

        except httpx.HTTPStatusError as e:
            logger.error(
                "nvidia_embedding_error",
                status_code=e.response.status_code,
                error=str(e),
            )
            raise RuntimeError(
                f"NVIDIA embedding error: {e.response.status_code}"
            ) from e
        except Exception as e:
            logger.error("nvidia_embedding_failed", error=str(e))
            raise RuntimeError(f"NVIDIA embedding failed: {str(e)}") from e

    def get_default_model(self) -> str:
        """Get default model name."""
        return self.default_model

    def get_default_embedding_model(self) -> str:
        """Get default embedding model name."""
        return self.default_embedding_model

    async def close(self):
        """Close the HTTP client."""
        await self.client.aclose()
