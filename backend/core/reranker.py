"""
backend/core/reranker.py
─────────────────────────
Cohere Rerank API — reorders retrieved chunks by true relevance.
Falls back to original order if Cohere is unavailable.
"""

from __future__ import annotations

from typing import Any, Dict, List

import cohere

from backend.core.config import settings

_cohere_client: cohere.Client | None = None


def _get_cohere() -> cohere.Client:
    global _cohere_client
    if _cohere_client is None:
        _cohere_client = cohere.Client(settings.cohere_api_key)
    return _cohere_client


def rerank_chunks(
    query: str,
    chunks: List[Dict[str, Any]],
    top_n: int = 5,
) -> List[Dict[str, Any]]:
    """
    Rerank chunks using Cohere Rerank v3.
    Returns top_n chunks sorted by rerank relevance score.
    Falls back to original order on any error.
    """
    if not settings.cohere_api_key or len(chunks) == 0:
        return chunks[:top_n]

    try:
        client = _get_cohere()
        documents = [c.get("content", "") for c in chunks]

        result = client.rerank(
            model="rerank-english-v3.0",
            query=query,
            documents=documents,
            top_n=top_n,
            return_documents=False,
        )

        reranked = []
        for r in result.results:
            chunk = dict(chunks[r.index])
            chunk["rerank_score"] = r.relevance_score
            reranked.append(chunk)

        return reranked

    except Exception:
        # Graceful degradation: return top_n by original vector score
        return sorted(chunks, key=lambda c: c.get("relevance_score", 0), reverse=True)[:top_n]
