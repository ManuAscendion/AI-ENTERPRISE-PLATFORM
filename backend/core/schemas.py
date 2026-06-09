"""
backend/core/schemas.py
───────────────────────
All Pydantic models used for:
  • API request / response validation
  • Structured LLM output parsing
  • Internal pipeline data transfer
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


# ══════════════════════════════════════════════════════════════════════════════
#  Enums
# ══════════════════════════════════════════════════════════════════════════════

class ComplexityLevel(str, Enum):
    SIMPLE = "simple"
    MEDIUM = "medium"
    COMPLEX = "complex"


class RiskLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class GovernanceStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class HallucinationRisk(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


# ══════════════════════════════════════════════════════════════════════════════
#  Classification — Function Calling Output
# ══════════════════════════════════════════════════════════════════════════════

class ClassificationResult(BaseModel):
    """Structured output from the single function-calling classification API call."""
    complexity: ComplexityLevel
    complexity_score: float = Field(ge=0.0, le=1.0)
    risk_level: RiskLevel
    risk_categories: List[str] = Field(default_factory=list)
    domain: str = "general"
    debate_required: bool = False
    requires_governance_review: bool = False
    reasoning: str = ""


# ══════════════════════════════════════════════════════════════════════════════
#  PII / Guardrails
# ══════════════════════════════════════════════════════════════════════════════

class PIIResult(BaseModel):
    has_pii: bool
    pii_types: List[str] = Field(default_factory=list)
    redacted_text: str
    entity_count: int = 0


class GuardrailResult(BaseModel):
    is_safe: bool
    triggered_rules: List[str] = Field(default_factory=list)
    risk_summary: str = ""


# ══════════════════════════════════════════════════════════════════════════════
#  RAG
# ══════════════════════════════════════════════════════════════════════════════

class DocumentChunk(BaseModel):
    chunk_id: str
    document_name: str
    section: str = ""
    content: str
    relevance_score: float = 0.0
    rerank_score: Optional[float] = None


class RAGContext(BaseModel):
    chunks: List[DocumentChunk]
    rewritten_query: str
    retrieval_method: str = "hybrid"    # hybrid | vector | keyword


# ══════════════════════════════════════════════════════════════════════════════
#  Routing
# ══════════════════════════════════════════════════════════════════════════════

class RoutingDecision(BaseModel):
    primary_model: str
    fallback_chain: List[str] = Field(default_factory=list)
    estimated_cost_per_1k_tokens: float = 0.0
    routing_reason: str = ""


# ══════════════════════════════════════════════════════════════════════════════
#  Debate Agents
# ══════════════════════════════════════════════════════════════════════════════

class AgentOutput(BaseModel):
    agent_role: str                     # advocate | critic | judge
    model_used: str
    output: str
    tokens_used: int = 0
    cost_inr: float = 0.0
    tools_called: List[str] = Field(default_factory=list)


class DebateResult(BaseModel):
    advocate: AgentOutput
    critic: AgentOutput
    judge: AgentOutput
    final_recommendation: str
    total_tokens: int = 0
    total_cost_inr: float = 0.0


# ══════════════════════════════════════════════════════════════════════════════
#  Cost Tracking
# ══════════════════════════════════════════════════════════════════════════════

class CostRecord(BaseModel):
    model: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    cost_usd: float
    cost_inr: float
    stage: str = ""     # classification | rewrite | rag | advocate | critic | judge


# ══════════════════════════════════════════════════════════════════════════════
#  Query Request / Response
# ══════════════════════════════════════════════════════════════════════════════

class QueryRequest(BaseModel):
    query: str = Field(min_length=3, max_length=4000)
    session_id: Optional[str] = None
    user_id: Optional[str] = "anonymous"
    force_debate: bool = False
    force_fresh: bool = False           # bypass semantic cache


class SourceCitation(BaseModel):
    document_name: str
    section: str = ""
    relevance_score: float = 0.0
    excerpt: str = ""


class QueryResponse(BaseModel):
    query_id: str
    original_query: str
    final_answer: str
    sources: List[SourceCitation] = Field(default_factory=list)
    confidence_score: float = 0.0
    hallucination_risk: HallucinationRisk = HallucinationRisk.MEDIUM
    cache_hit: bool = False
    debate_triggered: bool = False
    debate_result: Optional[DebateResult] = None
    classification: Optional[ClassificationResult] = None
    routing: Optional[RoutingDecision] = None
    cost_breakdown: List[CostRecord] = Field(default_factory=list)
    total_cost_inr: float = 0.0
    latency_ms: int = 0
    models_used: List[str] = Field(default_factory=list)
    governance_required: bool = False
    governance_id: Optional[str] = None


# ══════════════════════════════════════════════════════════════════════════════
#  Document Upload
# ══════════════════════════════════════════════════════════════════════════════

class DocumentUploadResponse(BaseModel):
    document_id: str
    filename: str
    chunk_count: int
    status: str
    message: str


# ══════════════════════════════════════════════════════════════════════════════
#  Governance
# ══════════════════════════════════════════════════════════════════════════════

class GovernanceItem(BaseModel):
    governance_id: str
    query_id: str
    query_preview: str
    risk_level: str
    triggered_rule: str
    pii_detected: bool
    pii_types: List[str] = Field(default_factory=list)
    risk_summary: str
    created_at: datetime
    status: GovernanceStatus


class GovernanceAction(BaseModel):
    governance_id: str
    action: GovernanceStatus           # approved | rejected
    reviewer_id: str = "admin"
    reviewer_note: str = ""


class AuditLogEntry(BaseModel):
    governance_id: str
    query_id: str
    query_preview: str
    action: str
    reviewer_id: str
    reviewer_note: str
    reviewed_at: Optional[datetime]
    created_at: datetime
    risk_level: str
    triggered_rule: str


# ══════════════════════════════════════════════════════════════════════════════
#  FinOps Dashboard
# ══════════════════════════════════════════════════════════════════════════════

class FinOpsSummary(BaseModel):
    total_cost_inr: float
    total_queries: int
    cache_hit_rate: float
    cost_saved_by_cache_inr: float
    cost_by_model: Dict[str, float]
    cost_by_day: List[Dict[str, Any]]
    avg_cost_per_query_inr: float
    top_expensive_queries: List[Dict[str, Any]]


# ══════════════════════════════════════════════════════════════════════════════
#  Memory
# ══════════════════════════════════════════════════════════════════════════════

class MemoryItem(BaseModel):
    memory_key: str
    memory_value: str
    confidence: float = 1.0


class UserMemoryResponse(BaseModel):
    user_id: str
    memories: List[MemoryItem]


# ══════════════════════════════════════════════════════════════════════════════
#  Evaluation
# ══════════════════════════════════════════════════════════════════════════════

class EvalQuery(BaseModel):
    query: str
    expected_keywords: List[str] = Field(default_factory=list)


class EvalResult(BaseModel):
    query: str
    answer_relevance: float
    context_relevance: float
    groundedness: float
    final_answer: str


class EvaluationRunResponse(BaseModel):
    run_id: str
    total_queries: int
    avg_answer_relevance: float
    avg_context_relevance: float
    avg_groundedness: float
    results: List[EvalResult]


# ══════════════════════════════════════════════════════════════════════════════
#  Feedback
# ══════════════════════════════════════════════════════════════════════════════

class FeedbackRequest(BaseModel):
    query_id: str
    rating: int = Field(ge=-1, le=1)
    comment: Optional[str] = None
    user_id: str = "anonymous"
