"""Finding model."""
from datetime import datetime
from sqlalchemy import Column, String, DateTime, JSON, ForeignKey, Numeric, Text
from sqlalchemy.dialects.postgresql import UUID, ARRAY
from sqlalchemy.orm import relationship
import uuid

from database.base import Base


class Finding(Base):
    """Finding model representing a research finding extracted from a source."""

    __tablename__ = "findings"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_id = Column(
        UUID(as_uuid=True),
        ForeignKey("research_sessions.id"),
        nullable=False,
        index=True,
    )
    source_id = Column(
        UUID(as_uuid=True), ForeignKey("sources.id"), nullable=True, index=True
    )
    content = Column(Text, nullable=False)
    summary = Column(Text, nullable=True)
    relevance_score = Column(Numeric(3, 2), nullable=True)
    confidence_score = Column(Numeric(3, 2), nullable=True)
    extracted_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    # Note: embedding column requires pgvector extension
    # embedding = Column(Vector(1536), nullable=True)
    finding_entities = Column(JSON, default=[], nullable=False)

    # Relationships
    session = relationship("ResearchSession", back_populates="findings")

    def __repr__(self) -> str:
        return f"<Finding(id={self.id}, content={self.content[:50]}...)>"
