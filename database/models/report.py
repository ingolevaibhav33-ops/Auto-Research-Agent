"""Report model."""
from datetime import datetime
from sqlalchemy import Column, String, DateTime, JSON, ForeignKey, Numeric, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
import uuid

from database.base import Base


class Report(Base):
    """Report model representing a generated research report."""

    __tablename__ = "reports"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_id = Column(
        UUID(as_uuid=True),
        ForeignKey("research_sessions.id"),
        nullable=False,
        unique=True,
    )
    content = Column(Text, nullable=False)
    format = Column(String(50), default="markdown", nullable=False)
    citations = Column(JSON, default=[], nullable=False)
    confidence_score = Column(Numeric(3, 2), nullable=True)
    generated_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    session = relationship("ResearchSession", back_populates="reports")

    def __repr__(self) -> str:
        return f"<Report(id={self.id}, session_id={self.session_id})>"
