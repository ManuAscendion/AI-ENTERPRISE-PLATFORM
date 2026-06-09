"""
backend/core/observability.py
──────────────────────────────
• Langfuse  – LLM-level tracing (every AI call gets a span)
• Prometheus – infrastructure metrics (request counts, latency, errors)
"""

from __future__ import annotations

import time
from contextlib import contextmanager
from typing import Any, Dict, Optional

from prometheus_client import Counter, Gauge, Histogram, generate_latest, CONTENT_TYPE_LATEST

from backend.core.config import settings

# ── Langfuse ──────────────────────────────────────────────────────────────────
try:
    from langfuse import Langfuse

    langfuse = Langfuse(
        public_key=settings.langfuse_public_key,
        secret_key=settings.langfuse_secret_key,
        host=settings.langfuse_host,
    )
    LANGFUSE_ENABLED = bool(settings.langfuse_public_key and settings.langfuse_secret_key)
except Exception:
    langfuse = None  # type: ignore
    LANGFUSE_ENABLED = False


def get_trace(name: str, user_id: str = "anonymous", session_id: str = "") -> Any:
    """Create a new Langfuse trace.  Returns a no-op stub if Langfuse is disabled."""
    if not LANGFUSE_ENABLED or langfuse is None:
        return _NoOpTrace()
    return langfuse.trace(name=name, user_id=user_id, session_id=session_id or None)


class _NoOpTrace:
    """Returned when Langfuse is not configured — silently swallows all calls."""
    def span(self, *a, **kw):  return self
    def generation(self, *a, **kw): return self
    def update(self, *a, **kw): return self
    def end(self, *a, **kw): return self
    def __enter__(self): return self
    def __exit__(self, *a): pass


def trace_llm_call(
    trace: Any,
    name: str,
    model: str,
    prompt: str,
    completion: str,
    tokens: Dict[str, int],
    cost_usd: float = 0.0,
    metadata: Optional[Dict] = None,
) -> None:
    """Record a single LLM call as a generation span inside a trace."""
    if not LANGFUSE_ENABLED or trace is None:
        return
    try:
        trace.generation(
            name=name,
            model=model,
            input=prompt[:2000],           # truncate huge prompts for UI readability
            output=completion[:2000],
            usage={
                "prompt_tokens": tokens.get("prompt", 0),
                "completion_tokens": tokens.get("completion", 0),
                "total_tokens": tokens.get("total", 0),
            },
            metadata={**(metadata or {}), "cost_usd": cost_usd},
        )
    except Exception:
        pass  # never let observability break the main pipeline


def flush_langfuse() -> None:
    if LANGFUSE_ENABLED and langfuse:
        try:
            langfuse.flush()
        except Exception:
            pass


# ── Prometheus Metrics ────────────────────────────────────────────────────────

REQUEST_COUNT = Counter(
    "enterprise_ai_requests_total",
    "Total number of queries processed",
    ["complexity", "risk_level", "cache_hit"],
)

REQUEST_LATENCY = Histogram(
    "enterprise_ai_request_latency_seconds",
    "End-to-end query latency in seconds",
    ["complexity"],
    buckets=[0.5, 1, 2, 5, 10, 20, 30, 60],
)

LLM_CALL_COUNT = Counter(
    "enterprise_ai_llm_calls_total",
    "Total LLM API calls",
    ["model", "stage"],
)

LLM_TOKEN_COUNT = Counter(
    "enterprise_ai_llm_tokens_total",
    "Total tokens consumed",
    ["model", "token_type"],
)

LLM_COST_INR = Counter(
    "enterprise_ai_cost_inr_total",
    "Cumulative cost in INR",
    ["model"],
)

CACHE_HIT_COUNT = Counter(
    "enterprise_ai_cache_hits_total",
    "Semantic cache hits",
)

GOVERNANCE_PENDING = Gauge(
    "enterprise_ai_governance_pending",
    "Number of queries awaiting governance review",
)

ERROR_COUNT = Counter(
    "enterprise_ai_errors_total",
    "Total errors by stage",
    ["stage"],
)

DEBATE_TRIGGER_COUNT = Counter(
    "enterprise_ai_debates_total",
    "Number of three-agent debates triggered",
)


def record_request(complexity: str, risk_level: str, cache_hit: bool, latency_s: float) -> None:
    REQUEST_COUNT.labels(complexity=complexity, risk_level=risk_level,
                         cache_hit=str(cache_hit)).inc()
    REQUEST_LATENCY.labels(complexity=complexity).observe(latency_s)
    if cache_hit:
        CACHE_HIT_COUNT.inc()


def record_llm_call(model: str, stage: str, prompt_tokens: int,
                    completion_tokens: int, cost_inr: float) -> None:
    LLM_CALL_COUNT.labels(model=model, stage=stage).inc()
    LLM_TOKEN_COUNT.labels(model=model, token_type="prompt").inc(prompt_tokens)
    LLM_TOKEN_COUNT.labels(model=model, token_type="completion").inc(completion_tokens)
    LLM_COST_INR.labels(model=model).inc(cost_inr)


def record_error(stage: str) -> None:
    ERROR_COUNT.labels(stage=stage).inc()


def get_metrics_response():
    return generate_latest(), CONTENT_TYPE_LATEST
