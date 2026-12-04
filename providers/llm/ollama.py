"""Ollama LLM provider for local models."""
from typing import Optional, Dict, Any, List
import httpx
import structlog

from providers.llm.base import BaseLLMProvider, LLMMessage, LLMResponse

logger = structlog.get_logger(__name__)


class OllamaProvider(BaseLLMProvider):
    """Ollama provider for running local models."""

    def __init__(self, config: Dict[str, Any]):
        """Initialize Ollama provider.

        Args:
            config: Configuration with base_url, model
        """
        super().__init__(config)
        self.base_url = config.get("base_url", "http://localhost:11434")
        self.default_model = config.get("model", "llama3.1")
        self.default_embedding_model = config.get("embedding_model", "nomic-embed-text")
        self.client = httpx.AsyncClient(
            base_url=self.base_url,
            timeout=120.0,  # Local models can be slower
        )

    async def chat_completion(
        self,
        messages: List[LLMMessage],
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        **kwargs
    ) -> LLMResponse:
        """Generate a chat completion using Ollama.

        Args:
            messages: List of conversation messages
            model: Model name (optional)
            temperature: Sampling temperature
            max_tokens: Maximum tokens to generate (num_predict in Ollama)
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
            "stream": False,
            "options": {
                "temperature": temperature,
            },
        }

        if max_tokens:
            payload["options"]["num_predict"] = max_tokens

        # Add any additional kwargs to options
        if kwargs:
            payload["options"].update(kwargs)

        try:
            logger.info(
                "ollama_chat_completion",
                model=model,
                message_count=len(messages),
            )

            response = await self.client.post("/api/chat", json=payload)
            response.raise_for_status()

            data = response.json()

            return LLMResponse(
                content=data["message"]["content"],
                model=model,
                usage={
                    "prompt_tokens": data.get("prompt_eval_count", 0),
                    "completion_tokens": data.get("eval_count", 0),
                    "total_tokens": data.get("prompt_eval_count", 0)
                    + data.get("eval_count", 0),
                },
                finish_reason="stop",
            )

        except httpx.ConnectError as e:
            logger.error("ollama_connection_error", error=str(e))
            raise RuntimeError(
                "Cannot connect to Ollama. "
                "Make sure Ollama is running at "
                f"{self.base_url}. Start it with: ollama serve"
            ) from e
        except httpx.HTTPStatusError as e:
            logger.error(
                "ollama_api_error",
                status_code=e.response.status_code,
                error=str(e),
            )
            raise RuntimeError(
                f"Ollama API error: {e.response.status_code} - {e.response.text}"
            ) from e
        except Exception as e:
            logger.error("ollama_completion_error", error=str(e))
            raise RuntimeError(f"Ollama completion failed: {str(e)}") from e

    async def embed_text(self, text: str, model: Optional[str] = None) -> List[float]:
        """Generate embeddings using Ollama embedding model.

        Args:
            text: Text to embed
            model: Embedding model name (optional)

        Returns:
            List of float values
        """
        model = model or self.default_embedding_model

        try:
            logger.info("ollama_embedding", model=model, text_length=len(text))

            response = await self.client.post(
                "/api/embed",
                json={"model": model, "input": text},
            )
            response.raise_for_status()

            data = response.json()
            return data["embedding"]

        except httpx.ConnectError as e:
            logger.error("ollama_connection_error", error=str(e))
            raise RuntimeError(
                "Cannot connect to Ollama. "
                f"Make sure Ollama is running at {self.base_url}"
            ) from e
        except httpx.HTTPStatusError as e:
            logger.error(
                "ollama_embedding_error",
                status_code=e.response.status_code,
                error=str(e),
            )
            raise RuntimeError(
                f"Ollama embedding error: {e.response.status_code}"
            ) from e
        except Exception as e:
            logger.error("ollama_embedding_failed", error=str(e))
            raise RuntimeError(f"Ollama embedding failed: {str(e)}") from e

    def get_default_model(self) -> str:
        """Get default model name."""
        return self.default_model

    def get_default_embedding_model(self) -> str:
        """Get default embedding model name."""
        return self.default_embedding_model

    async def close(self):
        """Close the HTTP client."""
        await self.client.aclose()
