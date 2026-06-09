"""Initial migration — create all tables

Revision ID: 001_initial
Revises:
Create Date: 2024-01-01 00:00:00.000000

NOTE: Column names and types are kept in sync with backend/core/database.py (ORM).
      The ORM is the source of truth. This migration reflects it exactly.
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision = "001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:

    # ── query_logs ────────────────────────────────────────────────────────────
    op.create_table(
        "query_logs",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("session_id", sa.String(64), nullable=True),
        sa.Column("user_id", sa.String(64), nullable=True),
        sa.Column("original_query", sa.Text, nullable=False),
        sa.Column("rewritten_query", sa.Text, nullable=True),
        sa.Column("complexity", sa.String(16), nullable=True),
        sa.Column("risk_level", sa.String(16), nullable=True),
        sa.Column("risk_categories", JSONB, nullable=True),
        sa.Column("domain", sa.String(32), nullable=True),
        sa.Column("debate_triggered", sa.Boolean, default=False),
        sa.Column("primary_model", sa.String(64), nullable=True),
        sa.Column("fallback_used", sa.Boolean, default=False),
        sa.Column("fallback_model", sa.String(64), nullable=True),
        sa.Column("final_answer", sa.Text, nullable=True),
        sa.Column("sources", JSONB, nullable=True),
        sa.Column("confidence_score", sa.Float, nullable=True),
        sa.Column("hallucination_risk", sa.String(8), nullable=True),
        sa.Column("cache_hit", sa.Boolean, default=False),
        sa.Column("total_tokens", sa.Integer, default=0),
        sa.Column("prompt_tokens", sa.Integer, default=0),
        sa.Column("completion_tokens", sa.Integer, default=0),
        sa.Column("estimated_cost_inr", sa.Float, default=0.0),
        sa.Column("model_cost_breakdown", JSONB, nullable=True),
        sa.Column("latency_ms", sa.Integer, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_query_logs_user_id", "query_logs", ["user_id"])
    op.create_index("ix_query_logs_session_id", "query_logs", ["session_id"])
    op.create_index("ix_query_logs_created_at", "query_logs", ["created_at"])

    # ── governance_records ────────────────────────────────────────────────────
    op.create_table(
        "governance_records",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("query_id", UUID(as_uuid=True), sa.ForeignKey("query_logs.id"), nullable=False),
        sa.Column("status", sa.String(16), default="pending"),
        sa.Column("triggered_rule", sa.String(128), nullable=True),
        sa.Column("risk_summary", sa.Text, nullable=True),
        sa.Column("pii_detected", sa.Boolean, default=False),
        sa.Column("pii_types", JSONB, nullable=True),
        sa.Column("reviewer_id", sa.String(64), nullable=True),
        sa.Column("reviewer_note", sa.Text, nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_governance_status", "governance_records", ["status"])

    # ── debate_records ────────────────────────────────────────────────────────
    op.create_table(
        "debate_records",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("query_id", UUID(as_uuid=True), sa.ForeignKey("query_logs.id"), nullable=False),
        sa.Column("advocate_output", sa.Text, nullable=True),
        sa.Column("advocate_model", sa.String(64), nullable=True),
        sa.Column("critic_output", sa.Text, nullable=True),
        sa.Column("critic_model", sa.String(64), nullable=True),
        sa.Column("judge_output", sa.Text, nullable=True),
        sa.Column("judge_model", sa.String(64), nullable=True),
        sa.Column("tools_called", JSONB, nullable=True),
        sa.Column("total_debate_tokens", sa.Integer, default=0),
        sa.Column("total_debate_cost_inr", sa.Float, default=0.0),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    # ── document_records ──────────────────────────────────────────────────────
    op.create_table(
        "document_records",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", sa.String(64), nullable=True),
        sa.Column("filename", sa.String(256), nullable=False),
        sa.Column("file_type", sa.String(32), nullable=True),
        sa.Column("file_size_bytes", sa.BigInteger, default=0),
        sa.Column("chunk_count", sa.Integer, default=0),
        sa.Column("weaviate_class", sa.String(64), default="DocumentChunk"),
        sa.Column("upload_status", sa.String(16), default="processing"),
        sa.Column("error_message", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_document_records_user_id", "document_records", ["user_id"])

    # ── user_memories ─────────────────────────────────────────────────────────
    op.create_table(
        "user_memories",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", sa.String(64), nullable=False),
        sa.Column("memory_key", sa.String(128), nullable=False),
        sa.Column("memory_value", sa.Text, nullable=False),
        sa.Column("confidence", sa.Float, default=1.0),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_user_memories_user_id", "user_memories", ["user_id"])

    # ── feedback_records ──────────────────────────────────────────────────────
    op.create_table(
        "feedback_records",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("query_id", UUID(as_uuid=True), sa.ForeignKey("query_logs.id"), nullable=False),
        sa.Column("user_id", sa.String(64), nullable=True),
        sa.Column("rating", sa.Integer, nullable=False),
        sa.Column("comment", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    # ── evaluation_runs ───────────────────────────────────────────────────────
    op.create_table(
        "evaluation_runs",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("run_name", sa.String(128), nullable=True),
        sa.Column("total_queries", sa.Integer, default=0),
        sa.Column("avg_answer_relevance", sa.Float, nullable=True),
        sa.Column("avg_context_relevance", sa.Float, nullable=True),
        sa.Column("avg_groundedness", sa.Float, nullable=True),
        sa.Column("results_json", JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    # ── prompt_versions ───────────────────────────────────────────────────────
    op.create_table(
        "prompt_versions",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("prompt_name", sa.String(128), nullable=False),
        sa.Column("version", sa.Integer, default=1),
        sa.Column("content", sa.Text, nullable=False),
        sa.Column("is_active", sa.Boolean, default=True),
        sa.Column("notes", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_prompt_versions_name", "prompt_versions", ["prompt_name"])


def downgrade() -> None:
    op.drop_table("prompt_versions")
    op.drop_table("evaluation_runs")
    op.drop_table("feedback_records")
    op.drop_table("user_memories")
    op.drop_table("document_records")
    op.drop_table("debate_records")
    op.drop_table("governance_records")
    op.drop_table("query_logs")
