"""
backend/api/routes.py
──────────────────────
All FastAPI route handlers grouped by domain.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.database import (
    DocumentRecord, EvaluationRun, FeedbackRecord,
    GovernanceRecord, QueryLog, UserMemory, get_db
)
from backend.core.schemas import (
    AuditLogEntry, DocumentUploadResponse, EvalQuery,
    EvaluationRunResponse, FeedbackRequest, FinOpsSummary,
    GovernanceAction, GovernanceItem, GovernanceStatus,
    QueryRequest, QueryResponse, UserMemoryResponse,
)
from backend.core.observability import GOVERNANCE_PENDING

# ── Router instances ──────────────────────────────────────────────────────────
query_router = APIRouter(prefix="/query", tags=["Query"])
document_router = APIRouter(prefix="/documents", tags=["Documents"])
governance_router = APIRouter(prefix="/governance", tags=["Governance"])
finops_router = APIRouter(prefix="/finops", tags=["FinOps"])
memory_router = APIRouter(prefix="/memory", tags=["Memory"])
eval_router = APIRouter(prefix="/eval", tags=["Evaluation"])
feedback_router = APIRouter(prefix="/feedback", tags=["Feedback"])


# ══════════════════════════════════════════════════════════════════════════════
#  Query Routes
# ══════════════════════════════════════════════════════════════════════════════

@query_router.post("", response_model=QueryResponse)
async def submit_query(
    request: QueryRequest,
    db: AsyncSession = Depends(get_db),
):
    """Main query endpoint — runs the full 15-step pipeline."""
    from backend.api.pipeline import process_query
    return await process_query(request, db)


@query_router.get("/history", response_model=List[Dict[str, Any]])
async def get_query_history(
    user_id: str = "anonymous",
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(QueryLog)
        .where(QueryLog.user_id == user_id)
        .order_by(QueryLog.created_at.desc())
        .limit(limit)
    )
    rows = result.scalars().all()
    return [
        {
            "query_id": str(r.id),
            "query": r.original_query[:200],
            "complexity": r.complexity,
            "risk_level": r.risk_level,
            "model": r.primary_model,
            "cost_inr": r.estimated_cost_inr,
            "cache_hit": r.cache_hit,
            "debate": r.debate_triggered,
            "latency_ms": r.latency_ms,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]


@query_router.get("/{query_id}", response_model=Dict[str, Any])
async def get_query_detail(query_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(QueryLog).where(QueryLog.id == uuid.UUID(query_id))
    )
    row = result.scalar_one_or_none()
    if not row:
        raise HTTPException(status_code=404, detail="Query not found")
    return {
        "query_id": str(row.id),
        "original_query": row.original_query,
        "rewritten_query": row.rewritten_query,
        "final_answer": row.final_answer,
        "sources": row.sources,
        "complexity": row.complexity,
        "risk_level": row.risk_level,
        "debate_triggered": row.debate_triggered,
        "confidence_score": row.confidence_score,
        "hallucination_risk": row.hallucination_risk,
        "total_tokens": row.total_tokens,
        "estimated_cost_inr": row.estimated_cost_inr,
        "model_cost_breakdown": row.model_cost_breakdown,
        "latency_ms": row.latency_ms,
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }


# ══════════════════════════════════════════════════════════════════════════════
#  Document Routes
# ══════════════════════════════════════════════════════════════════════════════

@document_router.post("/upload", response_model=DocumentUploadResponse)
async def upload_document(
    file: UploadFile = File(...),
    user_id: str = Form(default="anonymous"),
    db: AsyncSession = Depends(get_db),
):
    """Upload and ingest a document into the vector store."""
    from backend.core.document_pipeline import ingest_document, SUPPORTED_TYPES
    from pathlib import Path

    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in SUPPORTED_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{suffix}'. Supported: {sorted(SUPPORTED_TYPES)}"
        )

    document_id = str(uuid.uuid4())
    file_bytes = await file.read()

    # Save metadata
    doc_record = DocumentRecord(
        id=uuid.UUID(document_id),
        user_id=user_id,
        filename=file.filename or "unknown",
        file_type=suffix.lstrip("."),
        file_size_bytes=len(file_bytes),
        upload_status="processing",
    )
    db.add(doc_record)
    await db.flush()

    # Ingest
    chunk_count, errors = ingest_document(file_bytes, file.filename or "doc", document_id, user_id)

    doc_record.chunk_count = chunk_count
    doc_record.upload_status = "ready" if not errors else "failed"
    doc_record.error_message = "; ".join(errors) if errors else None

    return DocumentUploadResponse(
        document_id=document_id,
        filename=file.filename or "unknown",
        chunk_count=chunk_count,
        status=doc_record.upload_status,
        message=(
            f"Successfully ingested {chunk_count} chunks."
            if not errors else f"Partial failure: {'; '.join(errors)}"
        ),
    )


@document_router.post("/upload-url", response_model=DocumentUploadResponse)
async def upload_url(
    url: str,
    user_id: str = "anonymous",
    db: AsyncSession = Depends(get_db),
):
    """Ingest a web URL as a document."""
    from backend.core.document_pipeline import ingest_url

    document_id = str(uuid.uuid4())
    doc_record = DocumentRecord(
        id=uuid.UUID(document_id),
        user_id=user_id,
        filename=url[:200],
        file_type="url",
        upload_status="processing",
    )
    db.add(doc_record)
    await db.flush()

    chunk_count, errors = ingest_url(url, document_id, user_id)
    doc_record.chunk_count = chunk_count
    doc_record.upload_status = "ready" if not errors else "failed"

    return DocumentUploadResponse(
        document_id=document_id,
        filename=url,
        chunk_count=chunk_count,
        status=doc_record.upload_status,
        message=f"Ingested {chunk_count} chunks from URL." if not errors else str(errors),
    )


@document_router.get("/list", response_model=List[Dict[str, Any]])
async def list_documents(
    user_id: str = "anonymous",
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(DocumentRecord)
        .where(DocumentRecord.user_id == user_id)
        .order_by(DocumentRecord.created_at.desc())
    )
    rows = result.scalars().all()
    return [
        {
            "document_id": str(r.id),
            "filename": r.filename,
            "file_type": r.file_type,
            "file_size_bytes": r.file_size_bytes,
            "chunk_count": r.chunk_count,
            "status": r.upload_status,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]


@document_router.delete("/{document_id}")
async def delete_document(document_id: str, db: AsyncSession = Depends(get_db)):
    from backend.core.vector_store import delete_document_chunks

    result = await db.execute(
        select(DocumentRecord).where(DocumentRecord.id == uuid.UUID(document_id))
    )
    row = result.scalar_one_or_none()
    if not row:
        raise HTTPException(status_code=404, detail="Document not found")

    delete_document_chunks(document_id)
    await db.delete(row)
    return {"message": "Document deleted successfully"}


# ══════════════════════════════════════════════════════════════════════════════
#  Governance Routes
# ══════════════════════════════════════════════════════════════════════════════

@governance_router.get("/pending", response_model=List[GovernanceItem])
async def get_pending_governance(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(GovernanceRecord, QueryLog)
        .join(QueryLog, GovernanceRecord.query_id == QueryLog.id)
        .where(GovernanceRecord.status == "pending")
        .order_by(GovernanceRecord.created_at.desc())
    )
    items = []
    for gov, query in result.all():
        items.append(GovernanceItem(
            governance_id=str(gov.id),
            query_id=str(gov.query_id),
            query_preview=query.original_query[:300] if query else "N/A",
            risk_level=query.risk_level or "unknown" if query else "unknown",
            triggered_rule=gov.triggered_rule or "unknown",
            pii_detected=gov.pii_detected,
            pii_types=gov.pii_types or [],
            risk_summary=gov.risk_summary or "",
            created_at=gov.created_at,
            status=GovernanceStatus(gov.status),
        ))
    return items


@governance_router.post("/action")
async def governance_action(
    action: GovernanceAction,
    db: AsyncSession = Depends(get_db),
):
    """Approve or reject a pending governance item."""
    result = await db.execute(
        select(GovernanceRecord).where(GovernanceRecord.id == uuid.UUID(action.governance_id))
    )
    gov = result.scalar_one_or_none()
    if not gov:
        raise HTTPException(status_code=404, detail="Governance record not found")

    gov.status = action.action.value
    gov.reviewer_id = action.reviewer_id
    gov.reviewer_note = action.reviewer_note
    gov.reviewed_at = datetime.utcnow()

    GOVERNANCE_PENDING.dec()

    if action.action == GovernanceStatus.APPROVED:
        # Resume the pipeline for the original query
        query_result = await db.execute(
            select(QueryLog).where(QueryLog.id == gov.query_id)
        )
        query_log = query_result.scalar_one_or_none()
        if query_log:
            return {
                "message": "Query approved and queued for processing",
                "query_id": str(gov.query_id),
                "original_query": query_log.original_query,
            }

    return {"message": f"Query {action.action.value}", "governance_id": action.governance_id}


@governance_router.get("/audit", response_model=List[AuditLogEntry])
async def get_audit_log(
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(GovernanceRecord, QueryLog)
        .join(QueryLog, GovernanceRecord.query_id == QueryLog.id)
        .where(GovernanceRecord.status.in_(["approved", "rejected"]))
        .order_by(GovernanceRecord.reviewed_at.desc())
        .limit(limit)
    )
    entries = []
    for gov, query in result.all():
        entries.append(AuditLogEntry(
            governance_id=str(gov.id),
            query_id=str(gov.query_id),
            query_preview=query.original_query[:300] if query else "N/A",
            action=gov.status,
            reviewer_id=gov.reviewer_id or "unknown",
            reviewer_note=gov.reviewer_note or "",
            reviewed_at=gov.reviewed_at,
            created_at=gov.created_at,
            risk_level=query.risk_level or "unknown" if query else "unknown",
            triggered_rule=gov.triggered_rule or "",
        ))
    return entries


# ══════════════════════════════════════════════════════════════════════════════
#  FinOps Routes
# ══════════════════════════════════════════════════════════════════════════════

@finops_router.get("/summary", response_model=FinOpsSummary)
async def get_finops_summary(
    days: int = 30,
    db: AsyncSession = Depends(get_db),
):
    since = datetime.utcnow() - timedelta(days=days)

    result = await db.execute(
        select(QueryLog).where(QueryLog.created_at >= since)
    )
    logs = result.scalars().all()

    total_cost = sum(r.estimated_cost_inr or 0 for r in logs)
    total_queries = len(logs)
    cache_hits = sum(1 for r in logs if r.cache_hit)
    cache_hit_rate = cache_hits / total_queries if total_queries > 0 else 0.0
    avg_cost = total_cost / total_queries if total_queries > 0 else 0.0
    cache_saved = cache_hits * avg_cost  # approx

    # Cost by model
    model_costs: Dict[str, float] = {}
    for r in logs:
        if r.model_cost_breakdown:
            for model, cost in r.model_cost_breakdown.items():
                model_costs[model] = model_costs.get(model, 0) + (cost or 0)

    # Cost by day
    day_costs: Dict[str, float] = {}
    for r in logs:
        if r.created_at:
            day = r.created_at.strftime("%Y-%m-%d")
            day_costs[day] = day_costs.get(day, 0) + (r.estimated_cost_inr or 0)
    cost_by_day = [{"date": d, "cost_inr": round(c, 4)} for d, c in sorted(day_costs.items())]

    # Top expensive
    top = sorted(logs, key=lambda r: r.estimated_cost_inr or 0, reverse=True)[:10]
    top_expensive = [
        {
            "query_id": str(r.id),
            "query": r.original_query[:100],
            "cost_inr": r.estimated_cost_inr,
            "model": r.primary_model,
            "complexity": r.complexity,
        }
        for r in top
    ]

    return FinOpsSummary(
        total_cost_inr=round(total_cost, 4),
        total_queries=total_queries,
        cache_hit_rate=round(cache_hit_rate, 3),
        cost_saved_by_cache_inr=round(cache_saved, 4),
        cost_by_model={k: round(v, 4) for k, v in model_costs.items()},
        cost_by_day=cost_by_day,
        avg_cost_per_query_inr=round(avg_cost, 4),
        top_expensive_queries=top_expensive,
    )


# ══════════════════════════════════════════════════════════════════════════════
#  Memory Routes
# ══════════════════════════════════════════════════════════════════════════════

@memory_router.get("/{user_id}", response_model=UserMemoryResponse)
async def get_memories(user_id: str, db: AsyncSession = Depends(get_db)):
    from backend.core.memory_manager import get_user_memories
    memories = await get_user_memories(db, user_id)
    from backend.core.schemas import MemoryItem
    return UserMemoryResponse(
        user_id=user_id,
        memories=[MemoryItem(**m) for m in memories],
    )


@memory_router.delete("/{user_id}")
async def clear_memories(user_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(UserMemory).where(UserMemory.user_id == user_id))
    for row in result.scalars().all():
        await db.delete(row)
    return {"message": f"Cleared all memories for user {user_id}"}


# ══════════════════════════════════════════════════════════════════════════════
#  Evaluation Routes
# ══════════════════════════════════════════════════════════════════════════════

@eval_router.post("/run", response_model=EvaluationRunResponse)
async def run_evaluation(
    queries: Optional[List[EvalQuery]] = None,
    db: AsyncSession = Depends(get_db),
):
    from backend.evaluation.trulens_eval import run_trulens_evaluation
    result = run_trulens_evaluation(queries)

    # Persist run
    run = EvaluationRun(
        run_name=f"run_{result.run_id}",
        total_queries=result.total_queries,
        avg_answer_relevance=result.avg_answer_relevance,
        avg_context_relevance=result.avg_context_relevance,
        avg_groundedness=result.avg_groundedness,
        results_json=[r.dict() for r in result.results],
    )
    db.add(run)

    return result


@eval_router.get("/history", response_model=List[Dict[str, Any]])
async def get_eval_history(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(EvaluationRun).order_by(EvaluationRun.created_at.desc()).limit(20)
    )
    rows = result.scalars().all()
    return [
        {
            "run_id": str(r.id),
            "run_name": r.run_name,
            "total_queries": r.total_queries,
            "avg_answer_relevance": r.avg_answer_relevance,
            "avg_context_relevance": r.avg_context_relevance,
            "avg_groundedness": r.avg_groundedness,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]


# ══════════════════════════════════════════════════════════════════════════════
#  Feedback Routes
# ══════════════════════════════════════════════════════════════════════════════

@feedback_router.post("")
async def submit_feedback(
    feedback: FeedbackRequest,
    db: AsyncSession = Depends(get_db),
):
    record = FeedbackRecord(
        query_id=uuid.UUID(feedback.query_id),
        user_id=feedback.user_id,
        rating=feedback.rating,
        comment=feedback.comment,
    )
    db.add(record)
    return {"message": "Feedback recorded", "query_id": feedback.query_id}
