"""Knowledge tool — store and retrieve research findings via vector store.

Wraps the provider factory: SentenceTransformers embeddings + ChromaDB.
"""
import uuid
from typing import Any, Dict, List, Optional

import structlog

from providers.factory import get_embeddings, get_vector_store
from providers.vectorstore.base import Document
from tools.base import (
    BaseTool, ToolErrorType, ToolMetadata, ToolPermission, ToolResult,
)

logger = structlog.get_logger(__name__)


class KnowledgeTool(BaseTool):
    """Store documents/findings and perform semantic search over them."""

    def get_metadata(self) -> ToolMetadata:
        return ToolMetadata(
            name="knowledge_store",
            description=(
                "Store text chunks with metadata, or search stored knowledge "
                "semantically. Actions: 'store' | 'search' | 'count' | 'clear'."
            ),
            input_schema={
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "enum": ["store", "search", "count", "clear"],
                    },
                    "text": {"type": "string"},
                    "query": {"type": "string"},
                    "metadata": {"type": "object"},
                    "k": {"type": "integer", "default": 5, "maximum": 20},
                    "document_id": {"type": "string"},
                },
                "required": ["action"],
            },
            output_schema={
                "type": "object",
                "properties": {
                    "ids": {"type": "array", "items": {"type": "string"}},
                    "results": {"type": "array"},
                    "count": {"type": "integer"},
                },
            },
            parameters={"action": str, "text": str, "query": str,
                        "metadata": dict, "k": int},
            permissions={ToolPermission.WRITE, ToolPermission.DATABASE},
            timeout_seconds=60,
            max_retries=1,
        )

    def validate_params(self, params: Dict[str, Any]) -> bool:
        action = params.get("action")
        if action not in ("store", "search", "count", "clear"):
            return False
        if action == "store" and not params.get("text"):
            return False
        if action == "search" and not params.get("query"):
            return False
        return True

    async def execute(self, params: Dict[str, Any]) -> ToolResult:
        action = params["action"]
        store = get_vector_store()
        embeddings = get_embeddings()

        try:
            if action == "count":
                count = await store.count_documents()
                return ToolResult(success=True, data={"count": count})

            if action == "clear":
                await store.clear()
                return ToolResult(success=True, data={"cleared": True})

            if action == "store":
                texts = params["text"]
                if isinstance(texts, str):
                    texts = [texts]
                docs: List[Document] = []
                for i, text in enumerate(texts):
                    vec = await embeddings.embed_text(text)
                    docs.append(Document(
                        id=params.get("document_id") or f"doc-{uuid.uuid4().hex[:12]}",
                        content=text,
                        metadata=params.get("metadata") or {},
                        embedding=vec,
                    ))
                ids = await store.add_documents(docs)
                return ToolResult(success=True, data={"ids": ids})

            if action == "search":
                k = min(int(params.get("k", 5)), 20)
                vec = await embeddings.embed_text(params["query"])
                results = await store.similarity_search(vec, k=k)
                return ToolResult(
                    success=True,
                    data={
                        "results": [
                            {
                                "id": r.document.id,
                                "content": r.document.content[:1000],
                                "score": round(r.score, 4),
                                "metadata": r.document.metadata,
                            }
                            for r in results
                        ]
                    },
                )
        except Exception as e:
            logger.error("knowledge_tool_failed", action=action, error=str(e))
            return ToolResult(
                success=False,
                error=f"Knowledge store error: {type(e).__name__}: {e}",
                error_type=ToolErrorType.INTERNAL,
                retryable=True,
            )
        return ToolResult(success=False, error="unknown action",
                          error_type=ToolErrorType.VALIDATION)
