"""Base embedding provider interface."""
from abc import ABC, abstractmethod
from typing import List, Dict, Any


class BaseEmbeddingProvider(ABC):
    """Base class for embedding providers."""

    def __init__(self, config: Dict[str, Any]):
        """Initialize the embedding provider with configuration.

        Args:
            config: Provider-specific configuration
        """
        self.config = config

    @abstractmethod
    async def embed_text(self, text: str) -> List[float]:
        """Generate embedding for a single text.

        Args:
            text: Text to embed

        Returns:
            List of float values representing the embedding
        """
        pass

    @abstractmethod
    async def embed_texts(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for multiple texts.

        Args:
            texts: List of texts to embed

        Returns:
            List of embeddings (each is a list of floats)
        """
        pass

    @abstractmethod
    def get_embedding_dimension(self) -> int:
        """Get the dimension of the embedding vectors."""
        pass
