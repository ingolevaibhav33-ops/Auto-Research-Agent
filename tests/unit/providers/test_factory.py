"""Unit tests for provider factory."""
import pytest
from unittest.mock import Mock
from providers.factory import get_llm, get_embeddings, get_vector_store, close_providers


def test_get_llm_nvidia_requires_key():
    """Test that NVIDIA provider requires API key."""
    # Create a mock settings with required fields but no NVIDIA key
    mock_settings = Mock()
    mock_settings.llm_provider = "nvidia"
    mock_settings.nvidia_api_key = None
    mock_settings.nvidia_base_url = "https://integrate.api.nvidia.com/v1"
    mock_settings.nvidia_model = "meta/llama-3.1-405b-instruct"
    mock_settings.nvidia_embedding_model = "nvidia/nv-embedqa-e5-v5"

    # Patch get_settings to return mock
    import providers.factory as factory_module
    original_get_settings = factory_module.get_settings
    factory_module.get_settings = lambda: mock_settings

    try:
        with pytest.raises(ValueError, match="NVIDIA_API_KEY is required"):
            get_llm()
    finally:
        factory_module.get_settings = original_get_settings


def test_get_embeddings_sentence_transformers():
    """Test getting Sentence Transformers provider."""
    # Create a mock settings
    mock_settings = Mock()
    mock_settings.embedding_provider = "sentence_transformers"
    mock_settings.sentence_transformers_model = "sentence-transformers/all-MiniLM-L6-v2"

    # Patch get_settings and reset global
    import providers.factory as factory_module
    original_get_settings = factory_module.get_settings
    factory_module.get_settings = lambda: mock_settings
    factory_module._embedding_provider = None

    try:
        provider = get_embeddings()
        assert provider is not None
        assert provider.config["model"] == "sentence-transformers/all-MiniLM-L6-v2"
    finally:
        factory_module.get_settings = original_get_settings
        factory_module._embedding_provider = None


def test_get_vector_store_chroma():
    """Test getting Chroma vector store."""
    # Create a mock settings
    mock_settings = Mock()
    mock_settings.vector_db = "chroma"
    mock_settings.chroma_persist_directory = "./data/chroma"
    mock_settings.chroma_collection_name = "research_findings"

    # Patch get_settings and reset global
    import providers.factory as factory_module
    original_get_settings = factory_module.get_settings
    factory_module.get_settings = lambda: mock_settings
    factory_module._vector_store = None

    try:
        store = get_vector_store()
        assert store is not None
        assert store.config["persist_directory"] == "./data/chroma"
    finally:
        factory_module.get_settings = original_get_settings
        factory_module._vector_store = None


def test_invalid_llm_provider():
    """Test that invalid LLM provider raises error."""
    # Create a mock settings
    mock_settings = Mock()
    mock_settings.llm_provider = "invalid_provider"

    # Patch get_settings
    import providers.factory as factory_module
    original_get_settings = factory_module.get_settings
    factory_module.get_settings = lambda: mock_settings

    try:
        with pytest.raises(ValueError, match="Unknown LLM provider"):
            get_llm()
    finally:
        factory_module.get_settings = original_get_settings


def test_invalid_vector_store():
    """Test that invalid vector store raises error."""
    # Create a mock settings
    mock_settings = Mock()
    mock_settings.vector_db = "invalid_db"

    # Patch get_settings
    import providers.factory as factory_module
    original_get_settings = factory_module.get_settings
    factory_module.get_settings = lambda: mock_settings

    try:
        with pytest.raises(ValueError, match="Unknown vector store"):
            get_vector_store()
    finally:
        factory_module.get_settings = original_get_settings
