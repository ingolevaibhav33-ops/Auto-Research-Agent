"""Unit tests for embedding providers."""
import pytest
from typing import List
from providers.embeddings.base import BaseEmbeddingProvider


class MockEmbeddingProvider(BaseEmbeddingProvider):
    """Mock embedding provider for testing."""

    async def embed_text(self, text: str) -> List[float]:
        return [0.1] * 384

    async def embed_texts(self, texts: List[str]) -> List[List[float]]:
        return [[0.1] * 384 for _ in texts]

    def get_embedding_dimension(self) -> int:
        return 384


@pytest.mark.asyncio
async def test_mock_embedding_provider():
    """Test mock embedding provider."""
    provider = MockEmbeddingProvider(config={})
    assert provider.get_embedding_dimension() == 384


@pytest.mark.asyncio
async def test_embed_text():
    """Test single text embedding."""
    provider = MockEmbeddingProvider(config={})
    embedding = await provider.embed_text("Hello world")
    assert len(embedding) == 384


@pytest.mark.asyncio
async def test_embed_texts():
    """Test multiple text embeddings."""
    provider = MockEmbeddingProvider(config={})
    texts = ["Hello", "World"]
    embeddings = await provider.embed_texts(texts)
    assert len(embeddings) == 2
    assert all(len(emb) == 384 for emb in embeddings)


def test_sentence_transformers_provider():
    """Test Sentence Transformers provider initialization."""
    from providers.embeddings.sentence_transformers import (
        SentenceTransformersProvider,
    )

    provider = SentenceTransformersProvider(
        config={"model": "sentence-transformers/all-MiniLM-L6-v2"}
    )
    assert provider.model_name == "sentence-transformers/all-MiniLM-L6-v2"
