"""
backend/api/pipeline.py
────────────────────────
The complete end-to-end query pipeline — 15 steps as documented.

Step  1: PII scan
Step  2: Function-calling classification
Step  3: Semantic cache check
Step  4: Guardrail + governance check (pause → human review → resume)
Step  5: Query rewriting
Step  6: Hybrid search in Weaviate
Step  7: Reranking with Cohere
Step  8: Routing decision
Step  9: Initial RAG answer generation
Step 10: Debate (if triggered)
Step 11: Confidence + grounding score
Step 12: Long-term memory injection
Step 13: Cost recording to PostgreSQL
Step 14: Langfuse trace
Step 15: Return structured response
"""

from __future__ import annotations

import time
import uuid
from typing import Any, Dict, List, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from backend.core import (
    pii_detector,
    llm_router,
    vector_store,
    reranker as reranker_module,
    memory_manager,
)
from backend.core.config import settings
from backend.core.cost_calculator import calculate_cost
from backend.core.database import GovernanceRecord, QueryLog, DebateRecord
from backend.core.observability import (
    get_trace, trace_llm_call, record_request, record_llm_call,
    record_error, DEBATE_TRIGGER_COUNT, GOVERNANCE_PENDING
)
from backend.core.schemas import (
    ClassificationResult, CostRecord, GovernanceStatus,
    QueryRequest, QueryResponse, SourceCitation, HallucinationRisk
)
from backend.core.vector_store import cache_lookup, cache_store


async def process_query(
    request: QueryRequest,
    db: AsyncSession,
) -> QueryResponse:
    """Full pipeline. Returns QueryResponse."""
    start_time = time.time()
    query_id = str(uuid.uuid4())
    costs: List[CostRecord] = []
    models_used: List[str] = []

    trace = get_trace(
        name="enterprise_ai_query",
        user_id=request.user_id or "anonymous",
        session_id=request.session_id or "",
    )

    # ── Step 12 prep: fetch existing memories ────────────────────────────────
    user_memories = await memory_manager.get_user_memories(db, request.user_id or "anonymous")

    # ── Step 12 side-effect: extract new memories from query ─────────────────
    await memory_manager.process_query_for_memory(db, request.user_id or "anonymous", request.query)

    # ════════════════════════════════════════════════════════════════════════
    # STEP 1 — PII Scan
    # ════════════════════════════════════════════════════════════════════════
    pii_result = pii_detector.scan_and_redact(request.query)
    safe_query = pii_result.redacted_text  # use redacted version downstream

    # ════════════════════════════════════════════════════════════════════════
    # STEP 2 — Function-calling classification
    # ════════════════════════════════════════════════════════════════════════
    try:
        classification, class_cost = llm_router.classify_query(safe_query)
        costs.append(class_cost)
        models_used.append(class_cost.model)
        trace_llm_call(
            trace, "classification", class_cost.model,
            safe_query, str(classification.dict()),
            {"prompt": class_cost.prompt_tokens, "completion": class_cost.completion_tokens},
        )
    except Exception as e:
        record_error("classification")
        # Fallback classification
        from backend.core.schemas import ComplexityLevel, RiskLevel
        classification = ClassificationResult(
            complexity=ComplexityLevel.MEDIUM,
            complexity_score=0.5,
            risk_level=RiskLevel.LOW,
            risk_categories=[],
            domain="general",
            debate_required=False,
            requires_governance_review=False,
            reasoning=f"Fallback classification due to error: {e}",
        )

    # ════════════════════════════════════════════════════════════════════════
    # STEP 3 — Semantic cache check
    # ════════════════════════════════════════════════════════════════════════
    if not request.force_fresh:
        try:
            cached = cache_lookup(safe_query, settings.cache_similarity_threshold)
            if cached:
                latency_ms = int((time.time() - start_time) * 1000)
                record_request(
                    classification.complexity.value,
                    classification.risk_level.value,
                    True, (time.time() - start_time)
                )
                return QueryResponse(
                    query_id=query_id,
                    original_query=request.query,
                    final_answer=cached["cached_answer"],
                    sources=[
                        SourceCitation(**s) if isinstance(s, dict) else s
                        for s in cached.get("sources", [])
                    ],
                    confidence_score=cached.get("confidence_score", 0.8),
                    hallucination_risk=HallucinationRisk.LOW,
                    cache_hit=True,
                    classification=classification,
                    latency_ms=latency_ms,
                    models_used=["cache"],
                    total_cost_inr=0.0,
                )
        except Exception:
            pass  # Cache miss or error — continue

    # ════════════════════════════════════════════════════════════════════════
    # STEP 4 — Guardrail + Governance check
    # ════════════════════════════════════════════════════════════════════════
    is_safe_guardrail, triggered_rules = pii_detector.check_guardrails(safe_query)
    needs_governance = (
        not is_safe_guardrail
        or classification.requires_governance_review
        or pii_result.has_pii
    )

    governance_id: Optional[str] = None

    if needs_governance:
        gov_record = GovernanceRecord(
            query_id=uuid.UUID(query_id),
            status="pending",
            triggered_rule=", ".join(triggered_rules) if triggered_rules else "high_risk_classification",
            risk_summary=f"Risk: {classification.risk_level.value} | Rules: {triggered_rules}",
            pii_detected=pii_result.has_pii,
            pii_types=pii_result.pii_types,
        )

        # We need to log the query first so governance FK works
        query_log = QueryLog(
            id=uuid.UUID(query_id),
            session_id=request.session_id,
            user_id=request.user_id,
            original_query=request.query[:2000],
            complexity=classification.complexity.value,
            risk_level=classification.risk_level.value,
            risk_categories=classification.risk_categories,
            domain=classification.domain,
        )
        db.add(query_log)
        await db.flush()
        db.add(gov_record)
        await db.flush()
        governance_id = str(gov_record.id)

        GOVERNANCE_PENDING.inc()

        return QueryResponse(
            query_id=query_id,
            original_query=request.query,
            final_answer=(
                "⏸️ **Your query requires compliance review before processing.**\n\n"
                "A governance reviewer has been notified. Once approved, "
                "your query will be processed automatically. "
                f"You can track status in the Governance page using ID: `{governance_id}`"
            ),
            confidence_score=0.0,
            governance_required=True,
            governance_id=governance_id,
            classification=classification,
            latency_ms=int((time.time() - start_time) * 1000),
        )

    # ════════════════════════════════════════════════════════════════════════
    # STEP 5 — Query rewriting
    # ════════════════════════════════════════════════════════════════════════
    try:
        rewritten_query, rewrite_cost = llm_router.rewrite_query(safe_query)
        costs.append(rewrite_cost)
        models_used.append(rewrite_cost.model)
    except Exception:
        rewritten_query = safe_query

    # ════════════════════════════════════════════════════════════════════════
    # STEP 6 — Hybrid search
    # ════════════════════════════════════════════════════════════════════════
    try:
        raw_chunks = vector_store.hybrid_search(
            query=rewritten_query,
            user_id=request.user_id,
            limit=10,
        )
    except Exception:
        raw_chunks = []

    # ════════════════════════════════════════════════════════════════════════
    # STEP 7 — Reranking
    # ════════════════════════════════════════════════════════════════════════
    try:
        top_chunks = reranker_module.rerank_chunks(safe_query, raw_chunks, top_n=5)
    except Exception:
        top_chunks = raw_chunks[:5]

    # ════════════════════════════════════════════════════════════════════════
    # STEP 8 — Routing decision
    # ════════════════════════════════════════════════════════════════════════
    routing = llm_router.build_routing_decision(classification)

    # ════════════════════════════════════════════════════════════════════════
    # STEP 9 — Initial RAG answer
    # ════════════════════════════════════════════════════════════════════════
    try:
        initial_answer, rag_cost, model_used = llm_router.generate_rag_answer(
            query=safe_query,
            context_chunks=top_chunks,
            model=routing.primary_model,
            fallback_chain=routing.fallback_chain,
            user_memories=user_memories,
        )
        costs.append(rag_cost)
        models_used.append(model_used)
        trace_llm_call(
            trace, "rag_generation", model_used,
            safe_query, initial_answer[:500],
            {"prompt": rag_cost.prompt_tokens, "completion": rag_cost.completion_tokens},
        )
    except Exception as e:
        record_error("rag_generation")
        initial_answer = f"Unable to generate answer: {e}"
        model_used = routing.primary_model

    # ════════════════════════════════════════════════════════════════════════
    # STEP 10 — Debate (if triggered)
    # ════════════════════════════════════════════════════════════════════════
    debate_result = None
    debate_triggered = (
        classification.debate_required
        or request.force_debate
        or classification.risk_level.value == "high"
    )

    if debate_triggered:
        DEBATE_TRIGGER_COUNT.inc()
        try:
            from backend.agents.debate_crew import run_debate
            debate_result, debate_costs = run_debate(
                query=safe_query,
                context_chunks=top_chunks,
                initial_answer=initial_answer,
            )
            costs.extend(debate_costs)
            models_used.extend([
                debate_result.advocate.model_used,
                debate_result.critic.model_used,
                debate_result.judge.model_used,
            ])
            # Judge's final recommendation becomes the final answer
            initial_answer = debate_result.final_recommendation
        except Exception as e:
            record_error("debate")
            debate_triggered = False

    # ════════════════════════════════════════════════════════════════════════
    # STEP 11 — Confidence + grounding score
    # ════════════════════════════════════════════════════════════════════════
    confidence_score, hallucination_risk_str = llm_router.calculate_confidence_score(
        initial_answer, top_chunks
    )
    hallucination_risk = HallucinationRisk(hallucination_risk_str)

    # ════════════════════════════════════════════════════════════════════════
    # Build source citations
    # ════════════════════════════════════════════════════════════════════════
    sources = [
        SourceCitation(
            document_name=c.get("document_name", "Unknown"),
            section=c.get("section", ""),
            relevance_score=c.get("rerank_score") or c.get("relevance_score", 0.0),
            excerpt=c.get("content", "")[:200],
        )
        for c in top_chunks
    ]

    # ════════════════════════════════════════════════════════════════════════
    # STEP 13 — Cost recording to PostgreSQL
    # ════════════════════════════════════════════════════════════════════════
    total_cost_inr = sum(c.cost_inr for c in costs)
    total_tokens = sum(c.total_tokens for c in costs)
    latency_ms = int((time.time() - start_time) * 1000)

    try:
        query_log = QueryLog(
            id=uuid.UUID(query_id),
            session_id=request.session_id,
            user_id=request.user_id,
            original_query=request.query[:2000],
            rewritten_query=rewritten_query[:2000],
            complexity=classification.complexity.value,
            risk_level=classification.risk_level.value,
            risk_categories=classification.risk_categories,
            domain=classification.domain,
            debate_triggered=debate_triggered,
            primary_model=routing.primary_model,
            fallback_used=model_used != routing.primary_model,
            fallback_model=model_used if model_used != routing.primary_model else None,
            final_answer=initial_answer[:4000],
            sources=[s.dict() for s in sources],
            confidence_score=confidence_score,
            hallucination_risk=hallucination_risk_str,
            cache_hit=False,
            total_tokens=total_tokens,
            estimated_cost_inr=total_cost_inr,
            model_cost_breakdown={c.model: c.cost_inr for c in costs},
            latency_ms=latency_ms,
        )
        db.add(query_log)

        if debate_result:
            debate_record = DebateRecord(
                query_id=uuid.UUID(query_id),
                advocate_output=debate_result.advocate.output[:4000],
                advocate_model=debate_result.advocate.model_used,
                critic_output=debate_result.critic.output[:4000],
                critic_model=debate_result.critic.model_used,
                judge_output=debate_result.judge.output[:4000],
                judge_model=debate_result.judge.model_used,
                tools_called=debate_result.judge.tools_called,
                total_debate_tokens=debate_result.total_tokens,
                total_debate_cost_inr=debate_result.total_cost_inr,
            )
            db.add(debate_record)

        await db.flush()
    except Exception as e:
        record_error("db_write")

    # ════════════════════════════════════════════════════════════════════════
    # Cache the result for future identical/similar queries
    # ════════════════════════════════════════════════════════════════════════
    try:
        cache_store(
            query=safe_query,
            answer=initial_answer,
            sources=[s.dict() for s in sources],
            confidence_score=confidence_score,
            query_id=query_id,
        )
    except Exception:
        pass

    # ════════════════════════════════════════════════════════════════════════
    # STEP 14 — Prometheus metrics
    # ════════════════════════════════════════════════════════════════════════
    record_request(
        classification.complexity.value,
        classification.risk_level.value,
        False,
        time.time() - start_time,
    )
    for c in costs:
        record_llm_call(c.model, c.stage, c.prompt_tokens, c.completion_tokens, c.cost_inr)

    # ════════════════════════════════════════════════════════════════════════
    # STEP 15 — Return
    # ════════════════════════════════════════════════════════════════════════
    return QueryResponse(
        query_id=query_id,
        original_query=request.query,
        final_answer=initial_answer,
        sources=sources,
        confidence_score=confidence_score,
        hallucination_risk=hallucination_risk,
        cache_hit=False,
        debate_triggered=debate_triggered,
        debate_result=debate_result,
        classification=classification,
        routing=routing,
        cost_breakdown=costs,
        total_cost_inr=total_cost_inr,
        latency_ms=latency_ms,
        models_used=list(set(models_used)),
        governance_required=False,
    )
