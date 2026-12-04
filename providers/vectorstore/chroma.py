"""ChromaDB vector store provider (local, free)."""
from typing import List, Dict, Any, Optional
import structlog
import chromadb
from chromadb.config import Settings

from providers.vectorstore.base import BaseVectorStore, Document, SearchResult

logger = structlog.get_logger(__name__)


class ChromaVectorStore(BaseVectorStore):
    """ChromaDB provider for local vector storage."""

    def __init__(self, config: Dict[str, Any]):
        """Initialize ChromaDB provider.

        Args:
            config: Configuration with persist_directory, collection_name
        """
        super().__init__(config)
        self.persist_directory = config.get("persist_directory", "./data/chroma")
        self.collection_name = config.get("collection_name", "research_findings")

        # Initialize ChromaDB client
        self.client = chromadb.PersistentClient(
            path=self.persist_directory,
            settings=Settings(anonymized_telemetry=False),
        )

        # Get or create collection
        self.collection = self.client.get_or_create_collection(
            name=self.collection_name,
            metadata={"hnsw:space": "cosine"},
        )

        logger.info(
            "chroma_initialized",
            persist_directory=self.persist_directory,
            collection_name=self.collection_name,
        )

    async def add_documents(self, documents: List[Document]) -> List[str]:
        """Add documents to ChromaDB.

        Args:
            documents: List of documents to add

        Returns:
            List of document IDs
        """
        if not documents:
            return []

        ids = [doc.id for doc in documents]
        texts = [doc.content for doc in documents]
        embeddings = [doc.embedding for doc in documents]
        metadatas = [doc.metadata for doc in documents]

        # Filter out documents without embeddings
        valid_indices = [i for i, emb in enumerate(embeddings) if emb is not None]

        if not valid_indices:
            logger.warning("no_documents_with_embeddings")
            return []

        valid_ids = [ids[i] for i in valid_indices]
        valid_texts = [texts[i] for i in valid_indices]
        valid_embeddings = [embeddings[i] for i in valid_indices]
        valid_metadatas = [metadatas[i] for i in valid_indices]

        try:
            self.collection.add(
                ids=valid_ids,
                documents=valid_texts,
                embeddings=valid_embeddings,
                metadatas=valid_metadatas,
            )

            logger.info(
                "chroma_documents_added",
                count=len(valid_ids),
                collection=self.collection_name,
            )

            return valid_ids

        except Exception as e:
            logger.error("chroma_add_failed", error=str(e))
            raise RuntimeError(f"Failed to add documents to ChromaDB: {str(e)}") from e

    async def similarity_search(
        self,
        query_embedding: List[float],
        k: int = 5,
        filter_metadata: Optional[Dict[str, Any]] = None,
    ) -> List[SearchResult]:
        """Search for similar documents in ChromaDB.

        Args:
            query_embedding: Query vector
            k: Number of results to return
            filter_metadata: Optional metadata filter

        Returns:
            List of search results with scores
        """
        try:
            results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=k,
                where=filter_metadata,
            )

            if not results or not results["ids"][0]:
                return []

            search_results = []
            for i in range(len(results["ids"][0])):
                doc = Document(
                    id=results["ids"][0][i],
                    content=results["documents"][0][i],
                    metadata=results["metadatas"][0][i],
                )
                # ChromaDB returns distances, convert to similarity scores
                distance = results["distances"][0][i]
                score = 1 - distance  # Convert distance to similarity
                search_results.append(SearchResult(document=doc, score=score))

            logger.info(
                "chroma_search_completed",
                results_count=len(search_results),
                collection=self.collection_name,
            )

            return search_results

        except Exception as e:
            logger.error("chroma_search_failed", error=str(e))
            raise RuntimeError(f"ChromaDB search failed: {str(e)}") from e

    async def delete_document(self, document_id: str) -> bool:
        """Delete a document by ID.

        Args:
            document_id: ID of document to delete

        Returns:
            True if deleted, False otherwise
        """
        try:
            self.collection.delete(ids=[document_id])
            logger.info("chroma_document_deleted", document_id=document_id)
            return True
        except Exception as e:
            logger.error("chroma_delete_failed", document_id=document_id, error=str(e))
            return False

    async def get_document(self, document_id: str) -> Optional[Document]:
        """Get a document by ID.

        Args:
            document_id: ID of document to retrieve

        Returns:
            Document if found, None otherwise
        """
        try:
            results = self.collection.get(ids=[document_id])

            if not results or not results["ids"]:
                return None

            return Document(
                id=results["ids"][0],
                content=results["documents"][0],
                metadata=results["metadatas"][0],
            )

        except Exception as e:
            logger.error("chroma_get_failed", document_id=document_id, error=str(e))
            return None

    async def count_documents(self) -> int:
        """Count total documents in the store.

        Returns:
            Number of documents
        """
        try:
            return self.collection.count()
        except Exception as e:
            logger.error("chroma_count_failed", error=str(e))
            return 0

    async def clear(self) -> None:
        """Clear all documents from the store."""
        try:
            # Delete and recreate collection
            self.client.delete_collection(name=self.collection_name)
            self.collection = self.client.create_collection(
                name=self.collection_name,
                metadata={"hnsw:space": "cosine"},
            )
            logger.info("chroma_cleared", collection=self.collection_name)
        except Exception as e:
            logger.error("chroma_clear_failed", error=str(e))
            raise RuntimeError(f"Failed to clear ChromaDB: {str(e)}") from e
