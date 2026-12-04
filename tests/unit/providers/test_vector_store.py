"""Unit tests for vector store providers."""
import pytest
from typing import List
from providers.vectorstore.base import BaseVectorStore, Document, SearchResult


class MockVectorStore(BaseVectorStore):
    """Mock vector store for testing."""

    def __init__(self, config):
        super().__init__(config)
        self.documents = {}

    async def add_documents(self, documents: List[Document]) -> List[str]:
        ids = []
        for doc in documents:
            self.documents[doc.id] = doc
            ids.append(doc.id)
        return ids

    async def similarity_search(
        self, query_embedding, k=5, filter_metadata=None
    ) -> List[SearchResult]:
        # Return dummy results
        return [
            SearchResult(
                document=Document(
                    id="doc1", content="Test", metadata={}, embedding=query_embedding
                ),
                score=0.9,
            )
        ]

    async def delete_document(self, document_id: str) -> bool:
        if document_id in self.documents:
            del self.documents[document_id]
            return True
        return False

    async def get_document(self, document_id: str):
        return self.documents.get(document_id)

    async def count_documents(self) -> int:
        return len(self.documents)

    async def clear(self) -> None:
        self.documents.clear()


@pytest.mark.asyncio
async def test_mock_vector_store():
    """Test mock vector store."""
    store = MockVectorStore(config={})
    assert await store.count_documents() == 0

    doc = Document(id="test", content="Test content", metadata={}, embedding=[0.1] * 384)
    await store.add_documents([doc])
    assert await store.count_documents() == 1

    retrieved = await store.get_document("test")
    assert retrieved is not None
    assert retrieved.content == "Test content"

    await store.delete_document("test")
    assert await store.count_documents() == 0


def test_chroma_vector_store_initialization():
    """Test Chroma vector store initialization."""
    from providers.vectorstore.chroma import ChromaVectorStore

    store = ChromaVectorStore(
        config={"persist_directory": "./test_chroma", "collection_name": "test"}
    )
    assert store.persist_directory == "./test_chroma"
    assert store.collection_name == "test"
