"""Sentence Transformers embedding provider (local, free)."""
from typing import List, Dict, Any
import structlog

from providers.embeddings.base import BaseEmbeddingProvider

logger = structlog.get_logger(__name__)


class SentenceTransformersProvider(BaseEmbeddingProvider):
    """Sentence Transformers provider for local embeddings."""

    def __init__(self, config: Dict[str, Any]):
        """Initialize Sentence Transformers provider.

        Args:
            config: Configuration with model_name
        """
        super().__init__(config)
        self.model_name = config.get(
            "model", "sentence-transformers/all-MiniLM-L6-v2"
        )
        self._model = None

    def _get_model(self):
        """Lazy load the model."""
        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer

                logger.info("loading_sentence_transformers_model", model=self.model_name)
                self._model = SentenceTransformer(self.model_name)
            except ImportError:
                raise ImportError(
                    "sentence-transformers is not installed. "
                    "Install it with: pip install sentence-transformers"
                )
        return self._model

    async def embed_text(self, text: str) -> List[float]:
        """Generate embedding for a single text.

        Args:
            text: Text to embed

        Returns:
            List of float values
        """
        model = self._get_model()
        embedding = model.encode(text, convert_to_numpy=True)
        return embedding.tolist()

    async def embed_texts(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for multiple texts.

        Args:
            texts: List of texts to embed

        Returns:
            List of embeddings
        """
        model = self._get_model()
        embeddings = model.encode(texts, convert_to_numpy=True)
        return embeddings.tolist()

    def get_embedding_dimension(self) -> int:
        """Get the dimension of the embedding vectors."""
        model = self._get_model()
        return model.get_sentence_embedding_dimension()
