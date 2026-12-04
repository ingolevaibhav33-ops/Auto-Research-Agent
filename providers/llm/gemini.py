"""Google Gemini LLM provider (REST API via httpx)."""
from typing import Any, Dict, List, Optional

import httpx
import structlog

from providers.llm.base import BaseLLMProvider, LLMMessage, LLMResponse

logger = structlog.get_logger(__name__)

_GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta"


class GeminiProvider(BaseLLMProvider):
    """Google Gemini provider using the Generative Language REST API."""

    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.api_key = config.get("api_key")
        if not self.api_key:
            raise ValueError(
                "GEMINI_API_KEY (or GOOGLE_API_KEY) is required for Gemini provider."
            )
        self.base_url = (config.get("base_url") or _GEMINI_BASE).rstrip("/")
        self.default_model = config.get("model") or "gemini-2.5-flash"
        self.default_embedding_model = (
            config.get("embedding_model") or "text-embedding-004"
        )
        self.client = httpx.AsyncClient(base_url=self.base_url, timeout=60.0)

    async def chat_completion(
        self,
        messages: List[LLMMessage],
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        **kwargs: Any,
    ) -> LLMResponse:
        model = model or self.default_model
        system_parts: List[str] = []
        contents: List[Dict[str, Any]] = []
        for msg in messages:
            if msg.role == "system":
                system_parts.append(msg.content)
            else:
                role = "model" if msg.role == "assistant" else "user"
                contents.append({"role": role, "parts": [{"text": msg.content}]})

        if not contents:
            contents = [{"role": "user", "parts": [{"text": ""}]}]

        gen_config: Dict[str, Any] = {"temperature": temperature}
        if max_tokens:
            gen_config["maxOutputTokens"] = max_tokens

        payload: Dict[str, Any] = {
            "contents": contents,
            "generationConfig": gen_config,
        }
        if system_parts:
            payload["systemInstruction"] = {
                "parts": [{"text": "\n\n".join(system_parts)}]
            }

        try:
            logger.info(
                "gemini_chat_completion",
                model=model,
                message_count=len(messages),
            )
            response = await self.client.post(
                f"/models/{model}:generateContent",
                params={"key": self.api_key},
                json=payload,
            )
            response.raise_for_status()
            data = response.json()
            candidates = data.get("candidates") or []
            text = ""
            finish_reason = None
            if candidates:
                parts = candidates[0].get("content", {}).get("parts", [])
                text = "".join(p.get("text", "") for p in parts)
                finish_reason = candidates[0].get("finishReason")

            meta = data.get("usageMetadata") or {}
            usage = {
                "prompt_tokens": meta.get("promptTokenCount", 0),
                "completion_tokens": meta.get("candidatesTokenCount", 0),
                "total_tokens": meta.get("totalTokenCount", 0),
            }
            return LLMResponse(
                content=text,
                model=model,
                usage=usage,
                finish_reason=finish_reason,
            )
        except httpx.HTTPStatusError as e:
            logger.error(
                "gemini_api_error",
                status_code=e.response.status_code,
                error=str(e),
            )
            raise RuntimeError(
                f"Gemini API error: {e.response.status_code} - {e.response.text}"
            ) from e
        except Exception as e:
            logger.error("gemini_completion_error", error=str(e))
            raise RuntimeError(f"Gemini completion failed: {str(e)}") from e

    async def embed_text(
        self, text: str, model: Optional[str] = None
    ) -> List[float]:
        model = model or self.default_embedding_model
        try:
            response = await self.client.post(
                f"/models/{model}:embedContent",
                params={"key": self.api_key},
                json={"content": {"parts": [{"text": text}]}},
            )
            response.raise_for_status()
            data = response.json()
            return data["embedding"]["values"]
        except httpx.HTTPStatusError as e:
            raise RuntimeError(
                f"Gemini embedding error: {e.response.status_code} - {e.response.text}"
            ) from e
        except Exception as e:
            raise RuntimeError(f"Gemini embedding failed: {str(e)}") from e

    def get_default_model(self) -> str:
        return self.default_model

    def get_default_embedding_model(self) -> str:
        return self.default_embedding_model

    async def close(self) -> None:
        await self.client.aclose()
