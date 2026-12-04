"""Initial schema

Revision ID: 001
Revises:
Create Date: 2024-10-20 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = "001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create users table
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("subscription_tier", sa.String(50), nullable=False),
        sa.Column("user_preferences", postgresql.JSON(), nullable=False),
    )
    op.create_index(op.f("ix_users_email"), "users", ["email"], unique=True)

    # Create research_sessions table
    op.create_table(
        "research_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("query", sa.String(), nullable=False),
        sa.Column("state", sa.String(50), nullable=False),
        sa.Column("plan", postgresql.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
        sa.Column("session_metadata", postgresql.JSON(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
    )
    op.create_index(op.f("ix_research_sessions_state"), "research_sessions", ["state"])
    op.create_index(op.f("ix_research_sessions_user_id"), "research_sessions", ["user_id"])

    # Create research_tasks table
    op.create_table(
        "research_tasks",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("agent_type", sa.String(50), nullable=False),
        sa.Column("task_type", sa.String(50), nullable=False),
        sa.Column("status", sa.String(50), nullable=False),
        sa.Column("task_input", postgresql.JSON(), nullable=True),
        sa.Column("task_output", postgresql.JSON(), nullable=True),
        sa.Column("error_message", sa.String(), nullable=True),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
        sa.Column("retry_count", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["session_id"], ["research_sessions.id"]),
    )
    op.create_index(op.f("ix_research_tasks_session_id"), "research_tasks", ["session_id"])
    op.create_index(op.f("ix_research_tasks_status"), "research_tasks", ["status"])

    # Create sources table
    op.create_table(
        "sources",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("url", sa.String(), nullable=False),
        sa.Column("domain", sa.String(), nullable=False),
        sa.Column("source_type", sa.String(50), nullable=True),
        sa.Column("title", sa.String(), nullable=True),
        sa.Column("credibility_score", sa.Numeric(3, 2), nullable=True),
        sa.Column("last_verified_at", sa.DateTime(), nullable=True),
        sa.Column("source_metadata", postgresql.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index(op.f("ix_sources_domain"), "sources", ["domain"])
    op.create_index(op.f("ix_sources_url"), "sources", ["url"], unique=True)

    # Create findings table
    op.create_table(
        "findings",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("relevance_score", sa.Numeric(3, 2), nullable=True),
        sa.Column("confidence_score", sa.Numeric(3, 2), nullable=True),
        sa.Column("extracted_at", sa.DateTime(), nullable=False),
        sa.Column("finding_entities", postgresql.JSON(), nullable=False),
        sa.ForeignKeyConstraint(["session_id"], ["research_sessions.id"]),
        sa.ForeignKeyConstraint(["source_id"], ["sources.id"]),
    )
    op.create_index(op.f("ix_findings_session_id"), "findings", ["session_id"])
    op.create_index(op.f("ix_findings_source_id"), "findings", ["source_id"])

    # Create reports table
    op.create_table(
        "reports",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("format", sa.String(50), nullable=False),
        sa.Column("citations", postgresql.JSON(), nullable=False),
        sa.Column("confidence_score", sa.Numeric(3, 2), nullable=True),
        sa.Column("generated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["session_id"], ["research_sessions.id"]),
    )
    op.create_index(
        op.f("ix_reports_session_id"), "reports", ["session_id"], unique=True
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_reports_session_id"), table_name="reports")
    op.drop_table("reports")

    op.drop_index(op.f("ix_findings_source_id"), table_name="findings")
    op.drop_index(op.f("ix_findings_session_id"), table_name="findings")
    op.drop_table("findings")

    op.drop_index(op.f("ix_sources_url"), table_name="sources")
    op.drop_index(op.f("ix_sources_domain"), table_name="sources")
    op.drop_table("sources")

    op.drop_index(op.f("ix_research_tasks_status"), table_name="research_tasks")
    op.drop_index(op.f("ix_research_tasks_session_id"), table_name="research_tasks")
    op.drop_table("research_tasks")

    op.drop_index(op.f("ix_research_sessions_user_id"), table_name="research_sessions")
    op.drop_index(op.f("ix_research_sessions_state"), table_name="research_sessions")
    op.drop_table("research_sessions")

    op.drop_index(op.f("ix_users_email"), table_name="users")
    op.drop_table("users")
