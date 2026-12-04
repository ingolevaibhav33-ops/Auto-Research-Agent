"""Source model."""
from datetime import datetime
from sqlalchemy import Column, String, DateTime, JSON, Numeric
from sqlalchemy.dialects.postgresql import UUID
import uuid

from database.base import Base


class Source(Base):
    """Source model representing a research source (URL, paper, etc.)."""

    __tablename__ = "sources"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    url = Column(String, unique=True, nullable=False, index=True)
    domain = Column(String, nullable=False, index=True)
    source_type = Column(String(50), nullable=True)
    title = Column(String, nullable=True)
    credibility_score = Column(Numeric(3, 2), nullable=True)
    last_verified_at = Column(DateTime, nullable=True)
    source_metadata = Column(JSON, default={}, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    def __repr__(self) -> str:
        return f"<Source(id={self.id}, url={self.url[:50]}...)>"
