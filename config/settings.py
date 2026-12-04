"""Application settings and configuration."""
import os
from typing import Optional
from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Application
    app_name: str = "Research Agent"
    app_version: str = "0.1.0"
    debug: bool = Field(default=False, env="DEBUG")
    environment: str = Field(default="development", env="ENVIRONMENT")

    # Database
    database_url: str = Field(..., env="DATABASE_URL")
    database_pool_size: int = Field(default=20, env="DATABASE_POOL_SIZE")
    database_max_overflow: int = Field(default=10, env="DATABASE_MAX_OVERFLOW")

    # Redis
    redis_url: str = Field(..., env="REDIS_URL")
    redis_max_connections: int = Field(default=50, env="REDIS_MAX_CONNECTIONS")

    # LLM Provider Configuration
    llm_provider: str = Field(default="nvidia", env="LLM_PROVIDER")

    # NVIDIA NIM Configuration
    nvidia_api_key: Optional[str] = Field(default=None, env="NVIDIA_API_KEY")
    nvidia_base_url: str = Field(
        default="https://integrate.api.nvidia.com/v1", env="NVIDIA_BASE_URL"
    )
    nvidia_model: str = Field(
        default="meta/llama-3.1-405b-instruct", env="NVIDIA_MODEL"
    )
    nvidia_embedding_model: str = Field(
        default="nvidia/nv-embedqa-e5-v5", env="NVIDIA_EMBEDDING_MODEL"
    )

    # Ollama Configuration (Local)
    ollama_base_url: str = Field(default="http://localhost:11434", env="OLLAMA_BASE_URL")
    ollama_model: str = Field(default="llama3.1", env="OLLAMA_MODEL")
    ollama_embedding_model: str = Field(
        default="nomic-embed-text", env="OLLAMA_EMBEDDING_MODEL"
    )

    # Embedding Provider Configuration
    embedding_provider: str = Field(
        default="sentence_transformers", env="EMBEDDING_PROVIDER"
    )
    sentence_transformers_model: str = Field(
        default="sentence-transformers/all-MiniLM-L6-v2",
        env="SENTENCE_TRANSFORMERS_MODEL",
    )

    # Vector Database Configuration
    vector_db: str = Field(default="chroma", env="VECTOR_DB")
    chroma_persist_directory: str = Field(
        default="./data/chroma", env="CHROMA_PERSIST_DIRECTORY"
    )
    chroma_collection_name: str = Field(
        default="research_findings", env="CHROMA_COLLECTION_NAME"
    )

    # Legacy Pinecone Configuration (deprecated, kept for backward compatibility)
    pinecone_api_key: Optional[str] = Field(default=None, env="PINECONE_API_KEY")
    pinecone_environment: Optional[str] = Field(
        default=None, env="PINECONE_ENVIRONMENT"
    )
    pinecone_index_name_findings: str = Field(
        default="research-findings", env="PINECONE_INDEX_FINDINGS"
    )
    pinecone_index_name_entities: str = Field(
        default="knowledge-entities", env="PINECONE_INDEX_ENTITIES"
    )

    # Graph Database (Neo4j)
    neo4j_uri: str = Field(..., env="NEO4J_URI")
    neo4j_user: str = Field(..., env="NEO4J_USER")
    neo4j_password: str = Field(..., env="NEO4J_PASSWORD")

    # OpenAI / OpenAI-Compatible Configuration
    openai_api_key: Optional[str] = Field(default=None, env="OPENAI_API_KEY")
    openai_base_url: str = Field(
        default="https://api.openai.com/v1", env="OPENAI_BASE_URL"
    )
    openai_model: str = Field(default="gpt-4o-mini", env="OPENAI_MODEL")
    openai_embedding_model: str = Field(
        default="text-embedding-3-small", env="OPENAI_EMBEDDING_MODEL"
    )

    # Google Gemini Configuration
    gemini_api_key: Optional[str] = Field(default=None, env="GEMINI_API_KEY")
    gemini_model: str = Field(default="gemini-2.5-flash", env="GEMINI_MODEL")

    # Web Search
    google_search_api_key: str = Field(..., env="GOOGLE_SEARCH_API_KEY")
    google_search_engine_id: str = Field(..., env="GOOGLE_SEARCH_ENGINE_ID")

    # News API
    newsapi_key: str = Field(..., env="NEWSAPI_KEY")

    # Company Data
    crunchbase_api_key: Optional[str] = Field(default=None, env="CRUNCHBASE_API_KEY")

    # GitHub
    github_token: str = Field(..., env="GITHUB_TOKEN")

    # API
    api_host: str = Field(default="0.0.0.0", env="API_HOST")
    api_port: int = Field(default=8000, env="API_PORT")
    api_workers: int = Field(default=4, env="API_WORKERS")

    # JWT
    jwt_secret_key: str = Field(..., env="JWT_SECRET_KEY")
    jwt_algorithm: str = Field(default="HS256", env="JWT_ALGORITHM")
    jwt_access_token_expire_minutes: int = Field(
        default=15, env="JWT_ACCESS_TOKEN_EXPIRE_MINUTES"
    )
    jwt_refresh_token_expire_days: int = Field(
        default=7, env="JWT_REFRESH_TOKEN_EXPIRE_DAYS"
    )

    # Rate Limiting
    rate_limit_free: int = Field(default=10, env="RATE_LIMIT_FREE")
    rate_limit_pro: int = Field(default=100, env="RATE_LIMIT_PRO")
    rate_limit_enterprise: int = Field(
        default=1000, env="RATE_LIMIT_ENTERPRISE"
    )

    # Agent Configuration
    agent_timeout_seconds: int = Field(default=300, env="AGENT_TIMEOUT_SECONDS")
    agent_max_retries: int = Field(default=3, env="AGENT_MAX_RETRIES")
    agent_retry_backoff_seconds: int = Field(
        default=1, env="AGENT_RETRY_BACKOFF_SECONDS"
    )

    # Agentic Loop Limits (hard bounds — agent can never loop forever)
    agent_max_steps: int = Field(default=25, env="AGENT_MAX_STEPS")
    agent_max_cost_usd: float = Field(default=2.0, env="AGENT_MAX_COST_USD")
    agent_max_timeout_seconds: int = Field(
        default=1800, env="AGENT_MAX_TIMEOUT_SECONDS"
    )
    agent_max_plans: int = Field(default=3, env="AGENT_MAX_PLANS")
    agent_human_approval_enabled: bool = Field(
        default=False, env="AGENT_HUMAN_APPROVAL_ENABLED"
    )
    agent_human_approval_timeout_seconds: int = Field(
        default=300, env="AGENT_HUMAN_APPROVAL_TIMEOUT_SECONDS"
    )
    agent_memory_max_tokens: int = Field(
        default=16000, env="AGENT_MEMORY_MAX_TOKENS"
    )
    agent_memory_max_history: int = Field(
        default=200, env="AGENT_MEMORY_MAX_HISTORY"
    )

    # Tool Configuration
    tool_timeout_seconds: int = Field(default=60, env="TOOL_TIMEOUT_SECONDS")
    tool_max_retries: int = Field(default=3, env="TOOL_MAX_RETRIES")

    # Memory Configuration
    working_memory_ttl_seconds: int = Field(
        default=7200, env="WORKING_MEMORY_TTL_SECONDS"
    )  # 2 hours
    research_memory_ttl_days: int = Field(
        default=365, env="RESEARCH_MEMORY_TTL_DAYS"
    )  # 1 year
    source_memory_ttl_days: int = Field(
        default=30, env="SOURCE_MEMORY_TTL_DAYS"
    )  # 30 days

    # Evaluation Configuration
    citation_accuracy_target: float = Field(
        default=0.95, env="CITATION_ACCURACY_TARGET"
    )
    factual_correctness_target: float = Field(
        default=0.90, env="FACTUAL_CORRECTNESS_TARGET"
    )
    hallucination_rate_target: float = Field(
        default=0.02, env="HALLUCINATION_RATE_TARGET"
    )

    # Monitoring
    enable_metrics: bool = Field(default=True, env="ENABLE_METRICS")
    enable_tracing: bool = Field(default=True, env="ENABLE_TRACING")
    prometheus_port: int = Field(default=9090, env="PROMETHEUS_PORT")

    # 24/7 Autonomous Daemon Configuration
    daemon_enabled: bool = Field(default=True, env="DAEMON_ENABLED")
    daemon_db_path: str = Field(default="./data/autonomous.db", env="DAEMON_DB_PATH")
    daemon_reports_dir: str = Field(
        default="./reports/autonomous", env="DAEMON_REPORTS_DIR"
    )
    daemon_poll_interval_seconds: float = Field(
        default=10.0, env="DAEMON_POLL_INTERVAL_SECONDS"
    )
    daemon_daily_budget_usd: float = Field(
        default=10.0, env="DAEMON_DAILY_BUDGET_USD"
    )
    daemon_auto_follow_up: bool = Field(default=True, env="DAEMON_AUTO_FOLLOW_UP")
    daemon_max_follow_up_depth: int = Field(
        default=1, env="DAEMON_MAX_FOLLOW_UP_DEPTH"
    )
    daemon_max_task_retries: int = Field(default=3, env="DAEMON_MAX_TASK_RETRIES")

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False


# Global settings instance (lazy initialization)
settings: Optional[Settings] = None


def get_settings() -> Settings:
    """Get the global settings instance, initializing if necessary."""
    global settings
    if settings is None:
        settings = Settings()
    return settings
