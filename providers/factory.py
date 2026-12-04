"""Provider factory for creating LLM, embedding, and vector store instances."""
import os
from typing import Dict, Any, Optional
import structlog

from config.settings import get_settings
from providers.llm.base import BaseLLMProvider
from providers.llm.gemini import GeminiProvider
from providers.llm.nvidia import NVIDIAProvider
from providers.llm.ollama import OllamaProvider
from providers.llm.openai import OpenAIProvider
from providers.embeddings.base import BaseEmbeddingProvider
from providers.embeddings.sentence_transformers import SentenceTransformersProvider
from providers.vectorstore.base import BaseVectorStore
from providers.vectorstore.chroma import ChromaVectorStore

logger = structlog.get_logger(__name__)

# Global provider instances (lazy initialization)
_llm_provider: Optional[BaseLLMProvider] = None
_embedding_provider: Optional[BaseEmbeddingProvider] = None
_vector_store: Optional[BaseVectorStore] = None


def get_llm() -> BaseLLMProvider:
    """Get the configured LLM provider.

    Returns:
        BaseLLMProvider instance

    Raises:
        ValueError: If LLM_PROVIDER is not configured or invalid
    """
    global _llm_provider

    if _llm_provider is not None:
        return _llm_provider

    settings = get_settings()
    provider = getattr(settings, "llm_provider", "nvidia").lower()

    if provider == "auto":
        if getattr(settings, "nvidia_api_key", None):
            provider = "nvidia"
        elif getattr(settings, "openai_api_key", None) or os.environ.get("OPENAI_API_KEY"):
            provider = "openai"
        elif (
            getattr(settings, "gemini_api_key", None)
            or os.environ.get("GEMINI_API_KEY")
            or os.environ.get("GOOGLE_API_KEY")
        ):
            provider = "gemini"
        else:
            provider = "ollama"

    logger.info("initializing_llm_provider", provider=provider)

    if provider == "nvidia":
        config = {
            "api_key": getattr(settings, "nvidia_api_key", None),
            "base_url": getattr(settings, "nvidia_base_url", None),
            "model": getattr(settings, "nvidia_model", None),
            "embedding_model": getattr(settings, "nvidia_embedding_model", None),
        }
        _llm_provider = NVIDIAProvider(config)

    elif provider == "openai":
        config = {
            "api_key": getattr(settings, "openai_api_key", None) or os.environ.get("OPENAI_API_KEY"),
            "base_url": getattr(settings, "openai_base_url", None),
            "model": getattr(settings, "openai_model", "gpt-4o-mini"),
            "embedding_model": getattr(settings, "openai_embedding_model", "text-embedding-3-small"),
        }
        _llm_provider = OpenAIProvider(config)

    elif provider == "gemini":
        config = {
            "api_key": (
                getattr(settings, "gemini_api_key", None)
                or os.environ.get("GEMINI_API_KEY")
                or os.environ.get("GOOGLE_API_KEY")
            ),
            "model": getattr(settings, "gemini_model", "gemini-2.5-flash"),
        }
        _llm_provider = GeminiProvider(config)

    elif provider == "ollama":
        config = {
            "base_url": getattr(settings, "ollama_base_url", "http://localhost:11434"),
            "model": getattr(settings, "ollama_model", "llama3.1"),
            "embedding_model": getattr(settings, "ollama_embedding_model", "nomic-embed-text"),
        }
        _llm_provider = OllamaProvider(config)

    else:
        raise ValueError(
            f"Unknown LLM provider: {provider}. "
            f"Supported providers: nvidia, openai, gemini, ollama, auto"
        )

    return _llm_provider


def get_embeddings() -> BaseEmbeddingProvider:
    """Get the configured embedding provider.

    Returns:
        BaseEmbeddingProvider instance

    Raises:
        ValueError: If EMBEDDING_PROVIDER is not configured or invalid
    """
    global _embedding_provider

    if _embedding_provider is not None:
        return _embedding_provider

    settings = get_settings()
    provider = getattr(settings, "embedding_provider", "sentence_transformers").lower()

    logger.info("initializing_embedding_provider", provider=provider)

    if provider == "sentence_transformers":
        config = {
            "model": getattr(
                settings,
                "sentence_transformers_model",
                "sentence-transformers/all-MiniLM-L6-v2",
            )
        }
        _embedding_provider = SentenceTransformersProvider(config)

    else:
        raise ValueError(
            f"Unknown embedding provider: {provider}. "
            f"Supported providers: sentence_transformers"
        )

    return _embedding_provider


def get_vector_store() -> BaseVectorStore:
    """Get the configured vector store.

    Returns:
        BaseVectorStore instance

    Raises:
        ValueError: If VECTOR_DB is not configured or invalid
    """
    global _vector_store

    if _vector_store is not None:
        return _vector_store

    settings = get_settings()
    provider = getattr(settings, "vector_db", "chroma").lower()

    logger.info("initializing_vector_store", provider=provider)

    if provider == "chroma":
        config = {
            "persist_directory": getattr(
                settings, "chroma_persist_directory", "./data/chroma"
            ),
            "collection_name": getattr(settings, "chroma_collection_name", "research_findings"),
        }
        _vector_store = ChromaVectorStore(config)

    else:
        raise ValueError(
            f"Unknown vector store: {provider}. "
            f"Supported providers: chroma"
        )

    return _vector_store


async def close_providers():
    """Close all provider connections.

    Call this on application shutdown.
    """
    global _llm_provider, _embedding_provider, _vector_store

    if _llm_provider:
        if hasattr(_llm_provider, "close"):
            await _llm_provider.close()
        _llm_provider = None

    _embedding_provider = None
    _vector_store = None

    logger.info("providers_closed")
