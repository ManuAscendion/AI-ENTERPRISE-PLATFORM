"""
backend/main.py
────────────────
FastAPI application entry point.
Run with: uvicorn backend.main:app --reload --port 8000
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, JSONResponse

from backend.core.config import settings
from backend.core.database import create_all_tables
from backend.core.observability import get_metrics_response, flush_langfuse
from backend.api.routes import (
    document_router,
    eval_router,
    feedback_router,
    finops_router,
    governance_router,
    memory_router,
    query_router,
)

logging.basicConfig(level=getattr(logging, settings.log_level, logging.INFO))
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup / shutdown hooks."""
    logger.info("🚀 Starting Enterprise AI Decision Intelligence Platform")

    # Create DB tables (idempotent in dev)
    try:
        await create_all_tables()
        logger.info("✅ Database tables ready")
    except Exception as e:
        logger.warning(f"⚠️  DB table creation skipped: {e}")

    # Ensure Weaviate collections exist
    try:
        from backend.core.vector_store import ensure_collections
        ensure_collections()
        logger.info("✅ Weaviate collections ready")
    except Exception as e:
        logger.warning(f"⚠️  Weaviate setup skipped: {e}")

    yield

    # Shutdown
    flush_langfuse()
    from backend.core.vector_store import close_client
    close_client()
    logger.info("👋 Shutdown complete")


# ── App ───────────────────────────────────────────────────────────────────────
app = FastAPI(
    title="Enterprise AI Decision Intelligence Platform",
    description=(
        "AI governance, cost optimisation, multi-agent debate, "
        "RAG with full audit trail."
    ),
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# ── CORS ──────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],   # tighten in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Request timing middleware ─────────────────────────────────────────────────
@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    import time
    start = time.time()
    response = await call_next(request)
    process_time = time.time() - start
    response.headers["X-Process-Time"] = f"{process_time:.3f}s"
    return response

# ── Routers ───────────────────────────────────────────────────────────────────
app.include_router(query_router)
app.include_router(document_router)
app.include_router(governance_router)
app.include_router(finops_router)
app.include_router(memory_router)
app.include_router(eval_router)
app.include_router(feedback_router)


# ── Health + Metrics ──────────────────────────────────────────────────────────
@app.get("/health", tags=["Health"])
async def health_check():
    return {
        "status": "healthy",
        "env": settings.app_env,
        "version": "1.0.0",
    }


@app.get("/metrics", tags=["Observability"])
async def prometheus_metrics():
    """Prometheus scrape endpoint."""
    data, content_type = get_metrics_response()
    return Response(content=data, media_type=content_type)


@app.get("/", tags=["Health"])
async def root():
    return {
        "message": "Enterprise AI Decision Intelligence Platform",
        "docs": "/docs",
        "health": "/health",
    }
