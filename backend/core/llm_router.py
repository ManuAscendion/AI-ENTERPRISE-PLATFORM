"""
backend/core/llm_router.py
───────────────────────────
• Function-calling classification (one Groq call → structured JSON)
• Multi-provider routing with automatic fallback
• Query rewriting for better RAG retrieval
• All calls go through LiteLLM for provider abstraction
"""

from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Optional, Tuple

import litellm
from tenacity import retry, stop_after_attempt, wait_exponential

from backend.core.config import settings
from backend.core.cost_calculator import calculate_cost, extract_tokens_from_litellm
from backend.core.schemas import (
    ClassificationResult, ComplexityLevel, CostRecord, RiskLevel, RoutingDecision
)

# ── Configure LiteLLM ─────────────────────────────────────────────────────────
os.environ["ANTHROPIC_API_KEY"] = settings.anthropic_api_key
os.environ["OPENAI_API_KEY"] = settings.openai_api_key
os.environ["GOOGLE_API_KEY"] = settings.google_api_key
os.environ["GROQ_API_KEY"] = settings.groq_api_key

litellm.set_verbose = False

# ── Model Tiers ───────────────────────────────────────────────────────────────
MODEL_TIERS = {
    "simple": {
        "primary": "claude-3-haiku-20240307",
        "fallback": ["gpt-4o-mini", "gemini/gemini-1.5-flash"],
    },
    "medium": {
        "primary": "claude-3-5-sonnet-20241022",
        "fallback": ["gpt-4o", "gemini/gemini-1.5-pro"],
    },
    "complex": {
        "primary": "claude-3-opus-20240229",
        "fallback": ["gpt-4o", "gemini/gemini-1.5-pro"],
    },
}

CLASSIFICATION_MODEL = "groq/llama3-70b-8192"

# ── Classification Tool Schema ────────────────────────────────────────────────
CLASSIFICATION_FUNCTION = {
    "name": "classify_query",
    "description": (
        "Classify an enterprise query by complexity and risk level. "
        "Return structured JSON with all required fields."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "complexity": {
                "type": "string",
                "enum": ["simple", "medium", "complex"],
                "description": (
                    "simple: factual lookup, single-step; "
                    "medium: multi-step analysis; "
                    "complex: strategic, multi-domain, requires deep reasoning"
                ),
            },
            "complexity_score": {
                "type": "number",
                "description": "0.0 (trivial) to 1.0 (most complex)",
            },
            "risk_level": {
                "type": "string",
                "enum": ["low", "medium", "high"],
                "description": (
                    "high if query involves M&A, legal matters, PII, or major financial decisions"
                ),
            },
            "risk_categories": {
                "type": "array",
                "items": {"type": "string"},
                "description": "e.g. ['financial', 'legal', 'pii', 'strategic']",
            },
            "domain": {
                "type": "string",
                "description": "Primary domain: finance, legal, hr, strategy, operations, general",
            },
            "debate_required": {
                "type": "boolean",
                "description": "True if complexity=complex OR risk=high",
            },
            "requires_governance_review": {
                "type": "boolean",
                "description": "True if risk=high or sensitive financial/legal content detected",
            },
            "reasoning": {
                "type": "string",
                "description": "One sentence explaining the classification",
            },
        },
        "required": [
            "complexity", "complexity_score", "risk_level",
            "risk_categories", "domain", "debate_required",
            "requires_governance_review", "reasoning",
        ],
    },
}


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=5))
def classify_query(query: str) -> Tuple[ClassificationResult, CostRecord]:
    """
    Single function-calling API call to Groq/Llama3.
    Returns ClassificationResult + cost record.
    """
    response = litellm.completion(
        model=CLASSIFICATION_MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are an enterprise AI governance classifier. "
                    "Classify every query with precision. Be conservative on risk — "
                    "when in doubt, classify higher."
                ),
            },
            {"role": "user", "content": f"Classify this enterprise query:\n\n{query}"},
        ],
        tools=[{"type": "function", "function": CLASSIFICATION_FUNCTION}],
        tool_choice={"type": "function", "function": {"name": "classify_query"}},
        temperature=0,
        max_tokens=512,
    )

    # Extract function call arguments
    tool_call = response.choices[0].message.tool_calls[0]
    args = json.loads(tool_call.function.arguments)

    result = ClassificationResult(**args)

    tokens = extract_tokens_from_litellm(response.dict())
    cost_usd, cost_inr = calculate_cost(
        CLASSIFICATION_MODEL, tokens["prompt"], tokens["completion"]
    )
    cost_record = CostRecord(
        model=CLASSIFICATION_MODEL,
        prompt_tokens=tokens["prompt"],
        completion_tokens=tokens["completion"],
        total_tokens=tokens["total"],
        cost_usd=cost_usd,
        cost_inr=cost_inr,
        stage="classification",
    )

    return result, cost_record


def build_routing_decision(classification: ClassificationResult) -> RoutingDecision:
    """Map complexity to model tier."""
    tier = MODEL_TIERS[classification.complexity.value]
    return RoutingDecision(
        primary_model=tier["primary"],
        fallback_chain=tier["fallback"],
        routing_reason=(
            f"Complexity={classification.complexity.value}, "
            f"Risk={classification.risk_level.value}"
        ),
    )


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=5))
def rewrite_query(original_query: str) -> Tuple[str, CostRecord]:
    """
    Rewrite a conversational query into an optimised vector-search query.
    Uses cheap Groq model.
    """
    response = litellm.completion(
        model=CLASSIFICATION_MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a search query optimiser for an enterprise document retrieval system. "
                    "Rewrite the user's question into a concise, keyword-rich search query "
                    "that will retrieve the most relevant document chunks from a vector database. "
                    "Return ONLY the rewritten query — no explanation, no punctuation at the end."
                ),
            },
            {"role": "user", "content": f"Rewrite this query:\n{original_query}"},
        ],
        temperature=0,
        max_tokens=128,
    )

    rewritten = response.choices[0].message.content.strip()

    tokens = extract_tokens_from_litellm(response.dict())
    cost_usd, cost_inr = calculate_cost(CLASSIFICATION_MODEL, tokens["prompt"], tokens["completion"])

    return rewritten, CostRecord(
        model=CLASSIFICATION_MODEL,
        prompt_tokens=tokens["prompt"],
        completion_tokens=tokens["completion"],
        total_tokens=tokens["total"],
        cost_usd=cost_usd,
        cost_inr=cost_inr,
        stage="rewrite",
    )


def generate_rag_answer(
    query: str,
    context_chunks: List[Dict[str, Any]],
    model: str,
    fallback_chain: List[str],
    user_memories: Optional[List[Dict]] = None,
    stream: bool = False,
) -> Tuple[str, CostRecord, str]:
    """
    Generate a grounded answer using retrieved document context.
    Returns (answer, cost_record, model_used).
    Tries primary model first, falls back on failure.
    """
    context_text = "\n\n".join(
        f"[Source: {c.get('document_name','Unknown')} | Section: {c.get('section','')}]\n"
        f"{c.get('content','')}"
        for c in context_chunks
    )

    memory_text = ""
    if user_memories:
        memory_text = "\n".join(
            f"User context — {m['memory_key']}: {m['memory_value']}"
            for m in user_memories
        )

    system_prompt = (
        "You are an expert enterprise AI analyst. "
        "Answer the question using ONLY the provided document context. "
        "Cite the source document and section for every claim. "
        "If the context does not contain enough information, say so explicitly "
        "rather than guessing. Be precise, structured, and professional.\n"
    )
    if memory_text:
        system_prompt += f"\nPersonalisation context (use to tailor your response):\n{memory_text}\n"

    messages = [
        {"role": "system", "content": system_prompt},
        {
            "role": "user",
            "content": (
                f"DOCUMENT CONTEXT:\n{context_text}\n\n"
                f"QUESTION: {query}\n\n"
                "Provide a comprehensive grounded answer with source citations."
            ),
        },
    ]

    models_to_try = [model] + fallback_chain
    last_error = None

    for attempt_model in models_to_try:
        try:
            response = litellm.completion(
                model=attempt_model,
                messages=messages,
                temperature=0.1,
                max_tokens=2048,
                stream=False,
            )
            answer = response.choices[0].message.content

            tokens = extract_tokens_from_litellm(response.dict())
            cost_usd, cost_inr = calculate_cost(
                attempt_model, tokens["prompt"], tokens["completion"]
            )
            cost_record = CostRecord(
                model=attempt_model,
                prompt_tokens=tokens["prompt"],
                completion_tokens=tokens["completion"],
                total_tokens=tokens["total"],
                cost_usd=cost_usd,
                cost_inr=cost_inr,
                stage="rag_generation",
            )
            return answer, cost_record, attempt_model

        except Exception as e:
            last_error = e
            continue

    raise RuntimeError(f"All models failed: {last_error}")


def calculate_confidence_score(
    answer: str, context_chunks: List[Dict[str, Any]]
) -> Tuple[float, str]:
    """
    Estimate how grounded the answer is in the retrieved context.
    Returns (score 0-1, risk_label).
    Heuristic: overlap of answer sentences with context words.
    """
    if not context_chunks:
        return 0.1, "high"

    context_words = set()
    for chunk in context_chunks:
        context_words.update(chunk.get("content", "").lower().split())

    answer_sentences = answer.split(".")
    grounded = 0
    for sentence in answer_sentences:
        sentence_words = set(sentence.lower().split())
        if len(sentence_words) > 3:
            overlap = len(sentence_words & context_words) / len(sentence_words)
            if overlap > 0.3:
                grounded += 1

    score = min(grounded / max(len(answer_sentences), 1), 1.0)

    if score >= 0.7:
        risk = "low"
    elif score >= 0.4:
        risk = "medium"
    else:
        risk = "high"

    return round(score, 2), risk
