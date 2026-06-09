"""
backend/core/vector_store.py
─────────────────────────────
Weaviate Cloud v4 client wrapper.
Two collections:
  • DocumentChunk  — RAG document chunks with embeddings
  • SemanticCache  — previously answered queries for zero-cost replay
"""

from __future__ import annotations

import hashlib
import json
import uuid
from typing import Any, Dict, List, Optional, Tuple

import weaviate
from weaviate.classes.config import Configure, DataType, Property
from weaviate.classes.query import MetadataQuery, HybridFusion

from backend.core.config import settings

# ── Client singleton ──────────────────────────────────────────────────────────

_client: Optional[weaviate.WeaviateClient] = None


def get_weaviate_client() -> weaviate.WeaviateClient:
    global _client
    if _client is None or not _client.is_connected():
        _client = weaviate.connect_to_weaviate_cloud(
            cluster_url=settings.weaviate_url,
            auth_credentials=weaviate.auth.AuthApiKey(settings.weaviate_api_key),
        )
    return _client


# ── Collection names ──────────────────────────────────────────────────────────
DOCUMENT_COLLECTION = "DocumentChunk"
CACHE_COLLECTION = "SemanticCache"


# ── Bootstrap — create collections if they don't exist ───────────────────────

def ensure_collections() -> None:
    """Call once at startup."""
    client = get_weaviate_client()

    existing = {c.name for c in client.collections.list_all()}

    if DOCUMENT_COLLECTION not in existing:
        client.collections.create(
            name=DOCUMENT_COLLECTION,
            vectorizer_config=Configure.Vectorizer.text2vec_openai(),
            properties=[
                Property(name="document_name", data_type=DataType.TEXT),
                Property(name="document_id", data_type=DataType.TEXT),
                Property(name="section", data_type=DataType.TEXT),
                Property(name="content", data_type=DataType.TEXT),
                Property(name="chunk_index", data_type=DataType.INT),
                Property(name="user_id", data_type=DataType.TEXT),
                Property(name="file_type", data_type=DataType.TEXT),
            ],
        )

    if CACHE_COLLECTION not in existing:
        client.collections.create(
            name=CACHE_COLLECTION,
            vectorizer_config=Configure.Vectorizer.text2vec_openai(),
            properties=[
                Property(name="original_query", data_type=DataType.TEXT),
                Property(name="cached_answer", data_type=DataType.TEXT),
                Property(name="sources_json", data_type=DataType.TEXT),
                Property(name="confidence_score", data_type=DataType.NUMBER),
                Property(name="query_id", data_type=DataType.TEXT),
            ],
        )


# ── Document Operations ───────────────────────────────────────────────────────

def upsert_document_chunks(chunks: List[Dict[str, Any]]) -> int:
    """
    Insert a batch of document chunks.
    Each dict must have: document_name, document_id, section, content,
                         chunk_index, user_id, file_type
    Returns number of objects inserted.
    """
    client = get_weaviate_client()
    collection = client.collections.get(DOCUMENT_COLLECTION)

    with collection.batch.dynamic() as batch:
        for chunk in chunks:
            batch.add_object(properties=chunk)

    return len(chunks)


def hybrid_search(
    query: str,
    user_id: Optional[str] = None,
    limit: int = 10,
    alpha: float = 0.5,     # 0=keyword-only, 1=vector-only, 0.5=balanced
) -> List[Dict[str, Any]]:
    """
    Hybrid vector + BM25 search on DocumentChunk collection.
    Returns list of chunk dicts with relevance_score.
    """
    client = get_weaviate_client()
    collection = client.collections.get(DOCUMENT_COLLECTION)

    filters = None
    if user_id and user_id != "anonymous":
        from weaviate.classes.query import Filter
        filters = Filter.by_property("user_id").equal(user_id)

    results = collection.query.hybrid(
        query=query,
        alpha=alpha,
        fusion_type=HybridFusion.RELATIVE_SCORE,
        limit=limit,
        filters=filters,
        return_metadata=MetadataQuery(score=True, explain_score=True),
    )

    chunks = []
    for obj in results.objects:
        chunk = dict(obj.properties)
        chunk["chunk_id"] = str(obj.uuid)
        chunk["relevance_score"] = obj.metadata.score or 0.0
        chunks.append(chunk)

    return chunks


def delete_document_chunks(document_id: str) -> int:
    """Remove all chunks belonging to a document."""
    client = get_weaviate_client()
    collection = client.collections.get(DOCUMENT_COLLECTION)

    from weaviate.classes.query import Filter
    result = collection.data.delete_many(
        where=Filter.by_property("document_id").equal(document_id)
    )
    return result.successful


# ── Semantic Cache Operations ─────────────────────────────────────────────────

def cache_lookup(query: str, threshold: float = 0.92) -> Optional[Dict[str, Any]]:
    """
    Check if a semantically similar query was answered before.
    Returns cached answer dict or None.
    """
    if not settings.cache_enabled:
        return None

    client = get_weaviate_client()
    collection = client.collections.get(CACHE_COLLECTION)

    results = collection.query.near_text(
        query=query,
        certainty=threshold,
        limit=1,
        return_metadata=MetadataQuery(certainty=True, distance=True),
    )

    if not results.objects:
        return None

    obj = results.objects[0]
    certainty = obj.metadata.certainty or 0.0

    if certainty < threshold:
        return None

    props = dict(obj.properties)
    props["cache_certainty"] = certainty
    try:
        props["sources"] = json.loads(props.get("sources_json", "[]"))
    except Exception:
        props["sources"] = []

    return props


def cache_store(
    query: str,
    answer: str,
    sources: List[Dict],
    confidence_score: float,
    query_id: str,
) -> None:
    """Store a query + answer in the semantic cache."""
    client = get_weaviate_client()
    collection = client.collections.get(CACHE_COLLECTION)

    collection.data.insert(properties={
        "original_query": query,
        "cached_answer": answer,
        "sources_json": json.dumps(sources),
        "confidence_score": confidence_score,
        "query_id": query_id,
    })


def close_client() -> None:
    global _client
    if _client:
        try:
            _client.close()
        except Exception:
            pass
        _client = None
