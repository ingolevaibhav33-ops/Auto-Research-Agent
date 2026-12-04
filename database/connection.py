"""Database connection management."""
from contextlib import contextmanager
from typing import Generator, Optional
import asyncpg
from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import sessionmaker, Session
import structlog

from config.settings import get_settings

logger = structlog.get_logger(__name__)

# Global engine instances (lazy initialization)
async_engine: Optional[create_async_engine] = None
sync_engine: Optional[create_engine] = None
AsyncSessionLocal: Optional[async_sessionmaker] = None
SessionLocal: Optional[sessionmaker] = None


def _get_engines():
    """Initialize database engines if not already initialized."""
    global async_engine, sync_engine, AsyncSessionLocal, SessionLocal

    if async_engine is None:
        try:
            settings = get_settings()
            database_url = settings.database_url
            pool_size = settings.database_pool_size
            max_overflow = settings.database_max_overflow
            debug = settings.debug
        except Exception:
            # Use defaults if settings fail to load
            database_url = "postgresql://user:password@localhost:5432/research_agent"
            pool_size = 20
            max_overflow = 10
            debug = False

        # Async engine for PostgreSQL
        async_engine = create_async_engine(
            database_url.replace("postgresql://", "postgresql+asyncpg://"),
            pool_size=pool_size,
            max_overflow=max_overflow,
            echo=debug,
        )

        # Async session factory
        AsyncSessionLocal = async_sessionmaker(
            async_engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )

        # Sync engine for migrations and operations that don't need async
        sync_engine = create_engine(
            database_url,
            pool_size=pool_size,
            max_overflow=max_overflow,
            echo=debug,
        )

        # Sync session factory
        SessionLocal = sessionmaker(
            autocommit=False,
            autoflush=False,
            bind=sync_engine,
        )


def _ensure_engines():
    """Ensure engines are initialized."""
    if async_engine is None:
        _get_engines()


@contextmanager
def get_db_session() -> Generator[Session, None, None]:
    """Get a synchronous database session.

    Yields:
        Session: SQLAlchemy session.

    Example:
        with get_db_session() as session:
            session.query(User).all()
    """
    _ensure_engines()
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception as e:
        session.rollback()
        logger.error("database_session_error", error=str(e))
        raise
    finally:
        session.close()


async def get_async_db_session() -> AsyncSession:
    """Get an async database session.

    Returns:
        AsyncSession: Async SQLAlchemy session.

    Example:
        async with get_async_db_session() as session:
            await session.execute(select(User))
    """
    _ensure_engines()
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception as e:
            await session.rollback()
            logger.error("async_database_session_error", error=str(e))
            raise
        finally:
            await session.close()


async def check_database_connection() -> bool:
    """Check if the database connection is healthy.

    Returns:
        bool: True if connection is healthy, False otherwise.
    """
    try:
        settings = get_settings()
        # Test connection using asyncpg
        conn = await asyncpg.connect(settings.database_url)
        await conn.close()
        logger.info("database_connection_healthy")
        return True
    except Exception as e:
        logger.error("database_connection_failed", error=str(e))
        return False


async def close_database_connections() -> None:
    """Close all database connections.

    Call this on application shutdown.
    """
    global async_engine, sync_engine
    if async_engine:
        await async_engine.dispose()
    if sync_engine:
        sync_engine.dispose()
    logger.info("database_connections_closed")
