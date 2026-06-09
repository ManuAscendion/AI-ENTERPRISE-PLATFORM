"""
backend/core/database.py
────────────────────────
SQLAlchemy async engine + all ORM models.
Run  `alembic upgrade head`  (or call create_all() in dev) to create tables.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import (
    BigInteger, Boolean, Column, DateTime, Float, ForeignKey,
    Integer, String, Text, JSON, func, text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, relationship

from backend.core.config import settings

# ── Engine ────────────────────────────────────────────────────────────────────
engine = create_async_engine(
    settings.database_url,
    echo=(settings.app_env == "development"),
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_db() -> AsyncSession:  # FastAPI dependency
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


# ── Base ──────────────────────────────────────────────────────────────────────
class Base(DeclarativeBase):
    pass


# ── Models ────────────────────────────────────────────────────────────────────

class QueryLog(Base):
    """Every query ever made — the audit backbone of the system."""
    __tablename__ = "query_logs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_id = Column(String(64), nullable=True, index=True)
    user_id = Column(String(64), nullable=True, index=True)

    # Raw inputs
    original_query = Column(Text, nullable=False)
    rewritten_query = Column(Text, nullable=True)

    # Classification
    complexity = Column(String(16), nullable=True)      # simple | medium | complex
    risk_level = Column(String(16), nullable=True)      # low | medium | high
    risk_categories = Column(JSON, nullable=True)       # list[str]
    domain = Column(String(32), nullable=True)
    debate_triggered = Column(Boolean, default=False)

    # Routing
    primary_model = Column(String(64), nullable=True)
    fallback_used = Column(Boolean, default=False)
    fallback_model = Column(String(64), nullable=True)

    # Response
    final_answer = Column(Text, nullable=True)
    sources = Column(JSON, nullable=True)               # list of {doc, section, score}
    confidence_score = Column(Float, nullable=True)
    hallucination_risk = Column(String(8), nullable=True)  # low | medium | high
    cache_hit = Column(Boolean, default=False)

    # Cost
    total_tokens = Column(Integer, default=0)
    prompt_tokens = Column(Integer, default=0)
    completion_tokens = Column(Integer, default=0)
    estimated_cost_inr = Column(Float, default=0.0)
    model_cost_breakdown = Column(JSON, nullable=True)  # {model: cost}

    # Timing
    latency_ms = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relations
    governance_record = relationship("GovernanceRecord", back_populates="query", uselist=False)
    debate_record = relationship("DebateRecord", back_populates="query", uselist=False)
    feedback = relationship("FeedbackRecord", back_populates="query", uselist=False)


class GovernanceRecord(Base):
    """Human-in-the-loop approval / rejection records."""
    __tablename__ = "governance_records"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    query_id = Column(UUID(as_uuid=True), ForeignKey("query_logs.id"), nullable=False)

    status = Column(String(16), default="pending")   # pending | approved | rejected
    triggered_rule = Column(String(128), nullable=True)
    risk_summary = Column(Text, nullable=True)
    pii_detected = Column(Boolean, default=False)
    pii_types = Column(JSON, nullable=True)

    reviewer_id = Column(String(64), nullable=True)
    reviewer_note = Column(Text, nullable=True)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    query = relationship("QueryLog", back_populates="governance_record")


class DebateRecord(Base):
    """Three-agent debate outputs stored per query."""
    __tablename__ = "debate_records"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    query_id = Column(UUID(as_uuid=True), ForeignKey("query_logs.id"), nullable=False)

    advocate_output = Column(Text, nullable=True)
    advocate_model = Column(String(64), nullable=True)
    critic_output = Column(Text, nullable=True)
    critic_model = Column(String(64), nullable=True)
    judge_output = Column(Text, nullable=True)
    judge_model = Column(String(64), nullable=True)

    tools_called = Column(JSON, nullable=True)          # list of tool names Judge invoked
    total_debate_tokens = Column(Integer, default=0)
    total_debate_cost_inr = Column(Float, default=0.0)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    query = relationship("QueryLog", back_populates="debate_record")


class DocumentRecord(Base):
    """Metadata for every uploaded document."""
    __tablename__ = "document_records"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(String(64), nullable=True, index=True)
    filename = Column(String(256), nullable=False)
    file_type = Column(String(32), nullable=True)
    file_size_bytes = Column(BigInteger, default=0)
    chunk_count = Column(Integer, default=0)
    weaviate_class = Column(String(64), default="DocumentChunk")
    upload_status = Column(String(16), default="processing")  # processing | ready | failed
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class UserMemory(Base):
    """Long-term memory — persists user context across sessions."""
    __tablename__ = "user_memories"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(String(64), nullable=False, index=True)
    memory_key = Column(String(128), nullable=False)    # e.g. "role", "department"
    memory_value = Column(Text, nullable=False)
    confidence = Column(Float, default=1.0)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class FeedbackRecord(Base):
    """User thumbs up / down + optional comment on a response."""
    __tablename__ = "feedback_records"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    query_id = Column(UUID(as_uuid=True), ForeignKey("query_logs.id"), nullable=False)
    user_id = Column(String(64), nullable=True)
    rating = Column(Integer, nullable=False)            # 1 = thumbs up, -1 = thumbs down
    comment = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    query = relationship("QueryLog", back_populates="feedback")


class EvaluationRun(Base):
    """TruLens RAG Triad evaluation run results."""
    __tablename__ = "evaluation_runs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    run_name = Column(String(128), nullable=True)
    total_queries = Column(Integer, default=0)
    avg_answer_relevance = Column(Float, nullable=True)
    avg_context_relevance = Column(Float, nullable=True)
    avg_groundedness = Column(Float, nullable=True)
    results_json = Column(JSON, nullable=True)          # per-query breakdown
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class PromptVersion(Base):
    """Versioned prompt store — edit prompts without code changes."""
    __tablename__ = "prompt_versions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    prompt_name = Column(String(128), nullable=False, index=True)
    version = Column(Integer, default=1)
    content = Column(Text, nullable=False)
    is_active = Column(Boolean, default=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


# ── Helper ────────────────────────────────────────────────────────────────────

async def create_all_tables():
    """Call once on startup in dev to create all tables."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
