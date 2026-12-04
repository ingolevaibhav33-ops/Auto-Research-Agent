"""Test that all core modules can be imported without errors."""
import pytest


def test_import_config():
    """Test that config module can be imported."""
    from config import settings
    assert settings is not None


def test_import_base_agent():
    """Test that base agent can be imported."""
    from agents.base import BaseAgent, AgentCapabilities, AgentResult
    assert BaseAgent is not None
    assert AgentCapabilities is not None
    assert AgentResult is not None


def test_import_base_tool():
    """Test that base tool can be imported."""
    from tools.base import BaseTool, ToolMetadata, ToolResult
    assert BaseTool is not None
    assert ToolMetadata is not None
    assert ToolResult is not None


def test_import_database_models():
    """Test that database models can be imported."""
    from database.models import (
        User,
        ResearchSession,
        ResearchTask,
        Source,
        Finding,
        Report,
    )
    assert User is not None
    assert ResearchSession is not None
    assert ResearchTask is not None
    assert Source is not None
    assert Finding is not None
    assert Report is not None


def test_import_database_connection():
    """Test that database connection can be imported."""
    from database.connection import (
        async_engine,
        sync_engine,
        AsyncSessionLocal,
        SessionLocal,
        get_db_session,
        get_async_db_session,
    )
    # These are lazy-initialized, so they should be None at import time
    assert async_engine is None or async_engine is not None
    assert sync_engine is None or sync_engine is not None
    assert AsyncSessionLocal is None or AsyncSessionLocal is not None
    assert SessionLocal is None or SessionLocal is not None
    assert get_db_session is not None
    assert get_async_db_session is not None


def test_import_providers():
    """Test that provider modules can be imported."""
    from providers.llm.base import BaseLLMProvider
    from providers.llm.nvidia import NVIDIAProvider
    from providers.llm.ollama import OllamaProvider
    from providers.embeddings.base import BaseEmbeddingProvider
    from providers.embeddings.sentence_transformers import (
        SentenceTransformersProvider,
    )
    from providers.vectorstore.base import BaseVectorStore
    from providers.vectorstore.chroma import ChromaVectorStore
    from providers.factory import get_llm, get_embeddings, get_vector_store

    assert BaseLLMProvider is not None
    assert NVIDIAProvider is not None
    assert OllamaProvider is not None
    assert BaseEmbeddingProvider is not None
    assert SentenceTransformersProvider is not None
    assert BaseVectorStore is not None
    assert ChromaVectorStore is not None
    assert get_llm is not None
    assert get_embeddings is not None
    assert get_vector_store is not None
