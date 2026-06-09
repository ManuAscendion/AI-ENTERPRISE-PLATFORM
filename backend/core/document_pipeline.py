"""
backend/core/document_pipeline.py
───────────────────────────────────
Document ingestion:
  1. Accept file bytes (PDF, DOCX, XLSX, PPTX, CSV, TXT)
  2. Extract text with Unstructured
  3. Chunk into overlapping segments
  4. Upsert to Weaviate
"""

from __future__ import annotations

import io
import os
import tempfile
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from backend.core.vector_store import upsert_document_chunks

# ── Constants ─────────────────────────────────────────────────────────────────
CHUNK_SIZE = 512        # characters per chunk
CHUNK_OVERLAP = 64      # character overlap between chunks
MAX_CHUNKS = 2000       # safety limit per document

SUPPORTED_TYPES = {
    ".pdf", ".docx", ".doc", ".xlsx", ".xls",
    ".pptx", ".ppt", ".csv", ".txt", ".md",
}


def _extract_elements(file_bytes: bytes, filename: str) -> List[Any]:
    """Use Unstructured to parse any supported file format."""
    from unstructured.partition.auto import partition

    suffix = Path(filename).suffix.lower()
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(file_bytes)
        tmp_path = tmp.name

    try:
        elements = partition(filename=tmp_path, include_metadata=True)
    finally:
        os.unlink(tmp_path)

    return elements


def _chunk_text(text: str, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> List[str]:
    """Split text into overlapping chunks."""
    if len(text) <= size:
        return [text] if text.strip() else []

    chunks = []
    start = 0
    while start < len(text):
        end = start + size
        chunk = text[start:end]
        if chunk.strip():
            chunks.append(chunk.strip())
        start += size - overlap
        if len(chunks) >= MAX_CHUNKS:
            break

    return chunks


def ingest_document(
    file_bytes: bytes,
    filename: str,
    document_id: str,
    user_id: str = "anonymous",
) -> Tuple[int, List[str]]:
    """
    Full ingestion pipeline for a single document.
    Returns (chunk_count, list_of_errors).
    """
    errors: List[str] = []
    suffix = Path(filename).suffix.lower()

    if suffix not in SUPPORTED_TYPES:
        return 0, [f"Unsupported file type: {suffix}"]

    # ── Extract ───────────────────────────────────────────────────────────────
    try:
        elements = _extract_elements(file_bytes, filename)
    except Exception as e:
        # Fallback: try reading as plain text
        try:
            raw_text = file_bytes.decode("utf-8", errors="replace")
            elements = [type("El", (), {"text": raw_text, "category": "Text"})()]
        except Exception as e2:
            return 0, [f"Extraction failed: {e} | Fallback failed: {e2}"]

    # ── Assemble sections ─────────────────────────────────────────────────────
    # Group elements by their section / page heading
    sections: List[Tuple[str, str]] = []    # (section_title, content)
    current_title = "Introduction"
    current_content_parts: List[str] = []

    for el in elements:
        text = getattr(el, "text", "") or ""
        category = getattr(el, "category", "Text") or "Text"
        if not text.strip():
            continue

        if category in ("Title", "Header") and len(text) < 120:
            if current_content_parts:
                sections.append((current_title, " ".join(current_content_parts)))
            current_title = text.strip()
            current_content_parts = []
        else:
            current_content_parts.append(text.strip())

    if current_content_parts:
        sections.append((current_title, " ".join(current_content_parts)))

    if not sections:
        return 0, ["No extractable text found in document."]

    # ── Chunk ──────────────────────────────────────────────────────────────────
    chunks_to_insert: List[Dict[str, Any]] = []
    chunk_index = 0

    for section_title, section_content in sections:
        text_chunks = _chunk_text(section_content)
        for text_chunk in text_chunks:
            chunks_to_insert.append({
                "document_name": filename,
                "document_id": document_id,
                "section": section_title,
                "content": text_chunk,
                "chunk_index": chunk_index,
                "user_id": user_id,
                "file_type": suffix.lstrip("."),
            })
            chunk_index += 1

    if not chunks_to_insert:
        return 0, ["Document produced no text chunks after processing."]

    # ── Upsert to Weaviate ────────────────────────────────────────────────────
    try:
        count = upsert_document_chunks(chunks_to_insert)
    except Exception as e:
        errors.append(f"Weaviate upsert error: {e}")
        return 0, errors

    return count, errors


def ingest_url(url: str, document_id: str, user_id: str = "anonymous") -> Tuple[int, List[str]]:
    """Fetch a URL and ingest its content."""
    try:
        import httpx
        response = httpx.get(url, timeout=30, follow_redirects=True)
        response.raise_for_status()
        filename = url.split("/")[-1] or "webpage.html"
        if "." not in filename:
            filename = "webpage.html"
        return ingest_document(response.content, filename, document_id, user_id)
    except Exception as e:
        return 0, [f"URL fetch failed: {e}"]
