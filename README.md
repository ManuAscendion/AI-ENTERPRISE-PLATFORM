# Enterprise AI Decision Intelligence Platform

> **Production-grade GenAI governance system** — intelligent routing, PII protection, multi-agent debate, full observability, and FinOps cost tracking.

[![Python 3.11](https://img.shields.io/badge/python-3.11-blue.svg)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.104-green.svg)](https://fastapi.tiangolo.com)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.28-red.svg)](https://streamlit.io)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

---

## What This Solves

Large enterprises face four critical AI adoption problems. This platform solves all four:

| Problem | Solution |
|---------|----------|
| **Cost explosion** — no visibility into AI spend | Intelligent routing by complexity + semantic caching + FinOps dashboard |
| **Data security** — sensitive data sent to external AI APIs | Presidio PII detection + governance queue + audit logs |
| **Single-model risk** — one AI opinion for high-stakes decisions | 3-agent CrewAI debate (Claude Advocate → GPT-4o Critic → Gemini Judge) |
| **Hallucination** — AI answers that sound confident but are wrong | RAG grounding + confidence scoring + hallucination risk indicator |

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                    STREAMLIT FRONTEND                           │
│  Query | Documents | Governance | Audit | FinOps | Eval | Memory│
└──────────────────────────┬──────────────────────────────────────┘
                           │ HTTP
┌──────────────────────────▼──────────────────────────────────────┐
│                    FASTAPI BACKEND                              │
│                                                                 │
│  PII Scan → Classification → Cache → Guardrails → Governance   │
│      → Query Rewrite → Hybrid Search → Rerank → Route → RAG    │
│          → Debate (optional) → Confidence Score → Response     │
└──────┬──────────┬──────────┬──────────┬──────────┬─────────────┘
       │          │          │          │          │
  PostgreSQL  Weaviate    LiteLLM   Langfuse  Prometheus
   (Neon)     (Cloud)   (Multi-LLM)  (Traces)  (Metrics)
```

### The 15-Step Query Pipeline

1. **PII Scan** — Presidio scans for Aadhaar, PAN, phone, email, credit card. Redacts before any AI sees it.
2. **Function-calling Classification** — One Groq API call returns: complexity (simple/medium/complex), risk level, domain, debate flag. Structured JSON guaranteed.
3. **Semantic Cache Check** — Query vectorized, searched against Weaviate cached queries. Cache hit = zero AI cost.
4. **Guardrail Check** — Sensitive content patterns (financial advice, legal, medical) trigger governance queue.
5. **Governance Pause** — High-risk queries pause. Human reviewer approves/rejects in Streamlit. Audit record written.
6. **Query Rewriting** — Groq rewrites conversational query into optimized search terms for better retrieval.
7. **Hybrid Search** — Weaviate combines vector similarity (semantic) + BM25 (keyword). Top 10 chunks retrieved.
8. **Reranking** — Cohere Rerank reorders chunks by actual relevance. Top 5 sent to AI as context.
9. **Model Routing** — Complexity maps to model tier. Simple→Haiku, Medium→Sonnet, Complex→Opus. Fallback chain.
10. **RAG Answer Generation** — Grounded answer with source citations. Streaming response.
11. **Debate Trigger** — Complex/high-risk queries: CrewAI runs Advocate (Claude) → Critic (GPT-4o) → Judge (Gemini).
12. **Confidence Scoring** — Grounding score calculated. Hallucination risk: green/yellow/red.
13. **Memory Injection** — User's stored role/preferences pulled from PostgreSQL, injected into system prompt.
14. **Cost Recording** — Every token from every API call tracked in INR. Written to PostgreSQL.
15. **Langfuse Trace** — Full trace written with latency, tokens, cost, inputs/outputs at every stage.

---

## Technology Stack

| Layer | Technology | Why |
|-------|-----------|-----|
| Frontend | Streamlit | Rapid GenAI UI, Python-native |
| Backend API | FastAPI | Async, production-grade, auto-docs |
| Primary DB | PostgreSQL on Neon | Structured data, analytics queries |
| Vector DB | Weaviate Cloud | Hybrid search, semantic cache |
| LLM Abstraction | LiteLLM | Single interface for all providers |
| Classification | Groq + Llama 3 | Fastest/cheapest, every request |
| Primary LLM | Anthropic Claude | Best reasoning, reliable structured output |
| Fallback 1 | OpenAI GPT-4o | Provider redundancy |
| Fallback 2 | Google Gemini | Provider redundancy |
| Multi-Agent | CrewAI | 3-agent debate orchestration |
| PII Detection | Microsoft Presidio | Enterprise compliance requirement |
| Reranking | Cohere Rerank v3 | Better RAG answer quality |
| Observability | Langfuse Cloud | LLM-level tracing |
| Metrics | Prometheus + Grafana | Infrastructure observability |
| Evaluation | TruLens (RAG Triad) | Answer/Context Relevance + Groundedness |
| Prompt Testing | Promptfoo | Prompt unit testing |
| Documents | Unstructured | PDF, Word, Excel, PowerPoint, CSV |
| Validation | Pydantic | Guaranteed structured AI output |

---

## Getting Started

### Prerequisites

- Python 3.10+ 
- Git

### Step 1: Clone and Setup

```bash
git clone https://github.com/yourusername/enterprise-ai-platform.git
cd enterprise-ai-platform

# Run the setup script (creates venv, installs deps, downloads spaCy model)
bash scripts/setup.sh
```

### Step 2: Configure API Keys

Edit `.env` with your actual keys:

```bash
# Open .env in your editor
code .env    # or: nano .env
```

**Required services (all have free tiers):**

| Service | Where to get key | Free tier |
|---------|-----------------|-----------|
| Anthropic | [console.anthropic.com](https://console.anthropic.com) | Yes (limited) |
| OpenAI | [platform.openai.com](https://platform.openai.com) | $5 credit |
| Google AI | [aistudio.google.com](https://aistudio.google.com) | Yes |
| Groq | [console.groq.com](https://console.groq.com) | Yes (generous) |
| Cohere | [cohere.com/api-key](https://cohere.com) | Yes |
| Neon (PostgreSQL) | [neon.tech](https://neon.tech) | Yes (free forever) |
| Weaviate Cloud | [console.weaviate.cloud](https://console.weaviate.cloud) | Yes (sandbox) |
| Langfuse | [cloud.langfuse.com](https://cloud.langfuse.com) | Yes |

### Step 3: Database Setup

```bash
source venv/bin/activate
alembic upgrade head
```

### Step 4: Run Locally

```bash
# Option A: Run both services with one command
bash scripts/dev.sh

# Option B: Run separately
# Terminal 1 — Backend
source venv/bin/activate
uvicorn backend.main:app --reload --port 8000

# Terminal 2 — Frontend
source venv/bin/activate
streamlit run streamlit_app.py
```

Open **http://localhost:8501** for the UI, **http://localhost:8000/docs** for the API.

---

## Environment Variables Reference

```bash
# === LLM Providers ===
ANTHROPIC_API_KEY=sk-ant-...        # console.anthropic.com
OPENAI_API_KEY=sk-...               # platform.openai.com
GOOGLE_API_KEY=AIza...              # aistudio.google.com
GROQ_API_KEY=gsk_...                # console.groq.com (free)
COHERE_API_KEY=...                  # cohere.com (free)

# === Databases ===
DATABASE_URL=postgresql+asyncpg://... # neon.tech → Connection → AsyncPG URL
WEAVIATE_URL=https://xxx.weaviate.network  # console.weaviate.cloud → Cluster URL
WEAVIATE_API_KEY=...                # console.weaviate.cloud → API Keys

# === Observability ===
LANGFUSE_PUBLIC_KEY=pk-lf-...       # cloud.langfuse.com → Settings → API Keys
LANGFUSE_SECRET_KEY=sk-lf-...       # cloud.langfuse.com → Settings → API Keys
LANGFUSE_HOST=https://cloud.langfuse.com

# === App Config ===
ENVIRONMENT=development
LOG_LEVEL=INFO
BACKEND_URL=http://localhost:8000    # Change to Render URL when deployed
GOVERNANCE_AUTO_APPROVE=false       # Set true to skip human review in dev
CACHE_SIMILARITY_THRESHOLD=0.92     # 0.0-1.0, higher = stricter cache matching
DEBATE_COMPLEXITY_THRESHOLD=complex  # Minimum complexity that triggers debate
```

---

## Project Structure

```
enterprise-ai-platform/
├── backend/
│   ├── main.py                    # FastAPI app entry point
│   ├── core/
│   │   ├── config.py              # Settings with Pydantic
│   │   ├── database.py            # SQLAlchemy models + async engine
│   │   ├── schemas.py             # Pydantic request/response schemas
│   │   ├── observability.py       # Langfuse + Prometheus metrics
│   │   ├── vector_store.py        # Weaviate RAG + semantic cache
│   │   ├── cost_calculator.py     # Token cost calculation in INR
│   │   ├── pii_detector.py        # Presidio PII scan + guardrails
│   │   ├── llm_router.py          # LiteLLM multi-provider routing
│   │   ├── document_pipeline.py   # Unstructured document ingestion
│   │   ├── reranker.py            # Cohere reranking
│   │   └── memory_manager.py      # Long-term user memory
│   ├── agents/
│   │   └── debate_crew.py         # CrewAI 3-agent debate system
│   ├── api/
│   │   ├── pipeline.py            # 15-step query orchestration
│   │   └── routes.py              # All FastAPI endpoints
│   └── evaluation/
│       └── trulens_eval.py        # TruLens RAG Triad evaluation
├── frontend/
│   ├── app.py                     # Streamlit main + navigation
│   ├── api_client.py              # HTTP client for backend
│   └── pages/
│       ├── query_page.py          # Main query interface
│       ├── document_page.py       # Document upload/management
│       ├── governance_page.py     # Compliance approval queue
│       ├── audit_page.py          # Audit log viewer
│       ├── finops_page.py         # Cost & FinOps dashboard
│       ├── evaluation_page.py     # TruLens evaluation
│       ├── memory_page.py         # User memory viewer
│       └── health_page.py         # System health check
├── alembic/
│   ├── env.py                     # Alembic async config
│   └── versions/
│       └── 001_initial.py         # Initial database migration
├── tests/
│   └── promptfoo/
│       └── promptfoo.yaml         # Prompt unit tests
├── docs/
│   └── grafana_dashboard.json     # Grafana dashboard import
├── scripts/
│   ├── setup.sh                   # First-time setup
│   ├── dev.sh                     # Start both services
│   └── download_spacy.sh          # Download NER model
├── .streamlit/
│   ├── config.toml                # Streamlit theme
│   └── secrets.toml.example       # Secrets template for Streamlit Cloud
├── .env.example                   # Environment variable template
├── docker-compose.yml             # Local Docker development
├── Dockerfile.backend             # Backend container
├── Dockerfile.frontend            # Frontend container
├── render.yaml                    # Render deployment config
├── Procfile                       # Heroku/Render process file
├── streamlit_app.py               # Streamlit Cloud entry point
└── requirements.txt               # All Python dependencies
```

---

## Streamlit Pages

### 🔍 Query Page
Main interface. Ask questions about your uploaded documents. Shows:
- Response with source citations
- Confidence score + hallucination risk indicator (green/yellow/red)
- Debate transcript (Advocate / Critic / Judge) for complex queries
- Per-query cost breakdown by model

### 📄 Documents Page
Upload company documents (PDF, Word, Excel, PowerPoint, CSV) or ingest by URL.
Chunked, embedded, stored in Weaviate automatically.

### 🛡️ Governance Page
Pending queue of flagged queries. Reviewers see:
- Query preview, risk level, triggered rule
- Approve or Reject with notes
All decisions are permanently logged.

### 📋 Audit Log Page
Complete history of every governance decision. Filterable by date and action type. CSV export.

### 💰 FinOps Dashboard
- Total spend in INR
- Cost by model (bar chart)
- Daily spend trend (line chart)
- Cost distribution by provider (pie chart)
- Cache hit rate gauge (% queries served from cache at ₹0)
- Top 10 most expensive queries

### 📊 Evaluation Page
TruLens RAG Triad evaluation. One click runs 20 test queries and scores:
- **Answer Relevance** — does the answer address the question?
- **Context Relevance** — did retrieval find useful chunks?
- **Groundedness** — is the answer supported by documents or hallucinated?

### 🧠 Memory Page
View and manage per-user stored memories (role, department, preferences). Clear memory for any user.

### ❤️ Health Page
Backend health status, all service connections, raw Prometheus metrics.

---

## Deployment

### Backend → Render (Free Tier)

1. Push repo to GitHub
2. Go to [render.com](https://render.com) and create a new account
3. **New Web Service** → connect your GitHub repo
4. Build command: `pip install -r requirements.txt && python -m spacy download en_core_web_sm`
5. Start command: `uvicorn backend.main:app --host 0.0.0.0 --port $PORT`
6. Add all environment variables from `.env.example` in the Render dashboard
7. Note your Render URL (e.g. `https://your-app.onrender.com`)

### Frontend → Streamlit Community Cloud (Free)

1. Go to [share.streamlit.io](https://share.streamlit.io)
2. Connect GitHub repo
3. Main file: `streamlit_app.py`
4. Add secrets in Streamlit Cloud secrets manager (copy from `.streamlit/secrets.toml.example`)
5. Set `BACKEND_URL` to your Render backend URL

### Infrastructure → Use Your Own Free Accounts

| Service | URL | Action |
|---------|-----|--------|
| **PostgreSQL** | [neon.tech](https://neon.tech) | Create free database, copy connection string |
| **Weaviate** | [console.weaviate.cloud](https://console.weaviate.cloud) | Create free sandbox cluster, copy URL + API key |
| **Langfuse** | [cloud.langfuse.com](https://cloud.langfuse.com) | Create free account, copy public + secret keys |
| **Grafana Cloud** | [grafana.com](https://grafana.com) | Create free account, import `docs/grafana_dashboard.json` |

---

## Grafana Dashboard Setup

1. Create free account at [grafana.com](https://grafana.com)
2. Add a Prometheus data source pointing to your FastAPI `/metrics` endpoint
3. Import `docs/grafana_dashboard.json` — gets you 8 pre-built panels instantly:
   - Total queries processed
   - Total cost in INR
   - Cache hit rate
   - Pending governance items
   - Request rate per minute
   - p95 response latency
   - LLM API call count
   - Error rate

---

## Prompt Testing with Promptfoo

```bash
# Install promptfoo globally
npm install -g promptfoo

# Run classification prompt tests
cd tests/promptfoo
promptfoo eval

# View results
promptfoo view
```

The `tests/promptfoo/promptfoo.yaml` contains test cases verifying:
- Simple queries correctly classified as "simple"
- Complex strategic queries classified as "complex"  
- PII-containing queries flagged
- Financial queries trigger debate flag

---

## Resume Bullet Points

This project demonstrates:

- **Advanced RAG** — query rewriting, hybrid search (BM25+vector), Cohere reranking, multi-format documents
- **Multi-agent systems** — CrewAI 3-agent debate across 3 providers with tool use in Judge agent
- **Function calling** — structured classification replacing 2 LLM calls with 1, guaranteed JSON output
- **Enterprise governance** — Presidio PII detection, human-in-the-loop approval, permanent audit trail
- **Intelligent routing** — complexity-based model selection with automatic provider fallback
- **Semantic caching** — Weaviate-powered query deduplication reducing AI costs on repeated questions
- **Long-term memory** — cross-session user context stored in PostgreSQL, injected into system prompt
- **Streaming responses** — token-by-token response streaming via FastAPI + Streamlit
- **Full LLM observability** — Langfuse tracing every stage with latency, tokens, cost
- **Infrastructure metrics** — Prometheus + Grafana Cloud for API health and performance
- **RAG evaluation** — TruLens RAG Triad (Answer Relevance, Context Relevance, Groundedness)
- **Prompt testing** — Promptfoo for prompt regression testing
- **FinOps cost tracking** — per-request cost in INR attributed to model, visible on dashboards
- **Structured output validation** — Pydantic models for all AI responses

---

## Cost Estimates

| Service | Cost |
|---------|------|
| All infrastructure (Neon, Weaviate, Langfuse, Grafana, Render, Streamlit) | **₹0** |
| Groq (classification) | **₹0** (generous free tier) |
| Cohere (reranking) | **₹0** (free tier) |
| Anthropic/OpenAI/Google (actual LLM calls) | **₹300–800** for full development |

Total development cost to build and demo: **₹300–800**.

---

## License

MIT — use freely for portfolio, learning, and commercial projects.

---

## Questions?

Open an issue or reach out. This project is designed to be a comprehensive portfolio piece demonstrating senior-level GenAI engineering skills.
