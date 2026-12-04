"""Base vector store interface."""
from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass


@dataclass
class Document:
    """Document for vector store."""
    id: str
    content: str
    metadata: Dict[str, Any]
    embedding: Optional[List[float]] = None


@dataclass
class SearchResult:
    """Result from vector similarity search."""
    document: Document
    score: float


class BaseVectorStore(ABC):
    """Base class for vector store providers."""

    def __init__(self, config: Dict[str, Any]):
        """Initialize the vector store with configuration.

        Args:
            config: Provider-specific configuration
        """
        self.config = config

    @abstractmethod
    async def add_documents(self, documents: List[Document]) -> List[str]:
        """Add documents to the vector store.

        Args:
            documents: List of documents to add

        Returns:
            List of document IDs
        """
        pass

    @abstractmethod
    async def similarity_search(
        self,
        query_embedding: List[float],
        k: int = 5,
        filter_metadata: Optional[Dict[str, Any]] = None,
    ) -> List[SearchResult]:
        """Search for similar documents.

        Args:
            query_embedding: Query vector
            k: Number of results to return
            filter_metadata: Optional metadata filter

        Returns:
            List of search results with scores
        """
        pass

    @abstractmethod
    async def delete_document(self, document_id: str) -> bool:
        """Delete a document by ID.

        Args:
            document_id: ID of document to delete

        Returns:
            True if deleted, False otherwise
        """
        pass

    @abstractmethod
    async def get_document(self, document_id: str) -> Optional[Document]:
        """Get a document by ID.

        Args:
            document_id: ID of document to retrieve

        Returns:
            Document if found, None otherwise
        """
        pass

    @abstractmethod
    async def count_documents(self) -> int:
        """Count total documents in the store.

        Returns:
            Number of documents
        """
        pass

    @abstractmethod
    async def clear(self) -> None:
        """Clear all documents from the store."""
        pass
