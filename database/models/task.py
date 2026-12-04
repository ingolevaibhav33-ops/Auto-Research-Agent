"""Research task model."""
from datetime import datetime
from sqlalchemy import Column, String, DateTime, JSON, ForeignKey, Integer
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
import uuid

from database.base import Base


class ResearchTask(Base):
    """Research task model representing a single task within a research session."""

    __tablename__ = "research_tasks"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_id = Column(
        UUID(as_uuid=True),
        ForeignKey("research_sessions.id"),
        nullable=False,
        index=True,
    )
    agent_type = Column(String(50), nullable=False)
    task_type = Column(String(50), nullable=False)
    status = Column(String(50), nullable=False, index=True)
    task_input = Column(JSON, nullable=True)
    task_output = Column(JSON, nullable=True)
    error_message = Column(String, nullable=True)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    retry_count = Column(Integer, default=0, nullable=False)

    # Relationships
    session = relationship("ResearchSession", back_populates="tasks")

    def __repr__(self) -> str:
        return f"<ResearchTask(id={self.id}, agent_type={self.agent_type}, status={self.status})>"
