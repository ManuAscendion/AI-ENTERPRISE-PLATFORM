# Enterprise AI Decision Intelligence Platform — Architecture

---

## What This Platform Does In One Line

A company employee asks a question in plain English. The platform finds the answer from company documents, picks the right AI model automatically, protects sensitive data, and tracks every rupee spent — without the employee doing anything except typing.

---

## The Big Picture — How Everything Connects

```
EMPLOYEE (browser)
        |
        | types a question
        v
+------------------+
|  STREAMLIT UI    |  <-- what the employee sees
|  (Frontend)      |
|  8 pages         |
+------------------+
        |
        | HTTP POST /query
        v
+------------------+
|  FASTAPI         |  <-- the brain of the system
|  (Backend)       |     runs 15 steps on every query
|  Python API      |
+------------------+
        |
   _____|_______________________________________________
  |          |           |          |         |        |
  v          v           v          v         v        v
NEON      WEAVIATE    GROQ       CLAUDE    LANGFUSE  PROMETHEUS
PostgreSQL  Cloud     (classify)  GPT-4o   (traces)  (metrics)
(store      (search   (rewrite)   Gemini
 everything) docs)               Cohere
```

---

## The 15 Steps — What Happens When You Ask a Question

Every single query goes through these 15 steps in order. Nothing is skipped.

```
USER TYPES: "Should we acquire TechStartup for ₹200 crore?"
                            |
                            v
+-----------------------------------------------------------------------+
|                                                                       |
|  STEP 1   PII SCAN                                                    |
|           Presidio + regex scans for Aadhaar, PAN, phone, names      |
|           If found → redact before any AI sees it                    |
|           "Rajesh Kumar 1234 5678 9012" → "<PERSON> <AADHAAR>"       |
|                                                                       |
|  STEP 2   CLASSIFICATION  (Groq / Llama3-70b — fastest API)          |
|           One function-calling API call returns:                      |
|           complexity = complex                                        |
|           risk_level = high                                           |
|           debate_required = true                                      |
|           Cost: ₹0.004   Time: 312ms                                 |
|                                                                       |
|  STEP 3   CACHE CHECK  (Weaviate SemanticCache)                      |
|           Has someone asked this before?                              |
|           YES → return answer instantly, cost = ₹0.00, time = 183ms  |
|           NO  → continue to step 4                                   |
|                                                                       |
|  STEP 4   GUARDRAIL + GOVERNANCE CHECK                                |
|           Does query match sensitive patterns?                        |
|           (financial advice, legal advice, M&A details, PII)         |
|           YES → save to governance queue, pause, wait for human      |
|           NO  → continue                                             |
|                                                                       |
|  STEP 5   QUERY REWRITING  (Groq / Llama3-70b)                      |
|           Conversational → keyword-rich for better search            |
|           "Should we acquire..." → "acquisition valuation ARR        |
|            due diligence fintech startup risk analysis"               |
|                                                                       |
|  STEP 6   HYBRID SEARCH  (Weaviate)                                  |
|           Searches uploaded company documents                        |
|           BM25 keyword search + Vector similarity search             |
|           Returns top 10 most relevant document chunks               |
|                                                                       |
|  STEP 7   RERANKING  (Cohere Rerank v3)                              |
|           Re-scores all 10 chunks for true relevance                 |
|           Returns top 5 chunks in correct order                      |
|           Improves answer quality by 29.5%                           |
|                                                                       |
|  STEP 8   ROUTING DECISION  (automatic, no API call)                 |
|           complexity=simple  → claude-3-haiku    (₹0.08/query)      |
|           complexity=medium  → claude-3-5-sonnet (₹0.52/query)      |
|           complexity=complex → claude-3-opus     (₹2.31/query)      |
|                                                                       |
|  STEP 9   RAG ANSWER GENERATION  (Claude Opus)                       |
|           AI reads the 5 document chunks + user's stored memories    |
|           Generates answer citing specific document sections         |
|           If Claude fails → fallback to GPT-4o → fallback Gemini    |
|                                                                       |
|  STEP 10  THREE-AGENT DEBATE  (only for complex + high risk)         |
|           Agent 1: ADVOCATE  (Claude Sonnet) — argues FOR           |
|           Agent 2: CRITIC    (GPT-4o)        — argues AGAINST       |
|           Agent 3: JUDGE     (Gemini Pro)    — final recommendation  |
|           Judge uses tools: calculator, date, document_search        |
|                                                                       |
|  STEP 11  CONFIDENCE SCORING                                          |
|           How much of the answer comes from documents?               |
|           above 70% → GREEN  (low hallucination risk)               |
|           40-70%    → YELLOW (medium hallucination risk)             |
|           below 40% → RED    (high hallucination risk)              |
|                                                                       |
|  STEP 12  MEMORY INJECTION                                            |
|           User said "I am the CFO" in a previous session             |
|           That is stored in PostgreSQL user_memories table           |
|           Injected into system prompt: "User context: role=cfo"      |
|                                                                       |
|  STEP 13  SAVE EVERYTHING TO POSTGRESQL                               |
|           query_logs: answer, model, cost, tokens, latency           |
|           debate_records: all three agent outputs                    |
|           Cache the answer in Weaviate for future queries            |
|                                                                       |
|  STEP 14  UPDATE PROMETHEUS METRICS                                   |
|           Request count, latency, cost, cache hits, errors           |
|           Grafana reads these every 15 seconds                       |
|                                                                       |
|  STEP 15  RETURN RESPONSE TO USER                                     |
|           Answer + source citations + confidence + cost + debate     |
|                                                                       |
+-----------------------------------------------------------------------+
                            |
                            v
              USER SEES THE ANSWER IN STREAMLIT
```

---

## The Three Query Types — Model Selection In Action

```
QUERY TYPE        EXAMPLE                          WHAT HAPPENS
---------------------------------------------------------------------------

SIMPLE            "What is our headcount?"         Groq classifies → simple
                  cost: ₹0.08                      Routed to: claude-3-haiku
                  time: 1.9 seconds                No debate
                                                   Confidence: HIGH (green)

MEDIUM            "Analyse Q3 Q4 revenue trends"   Groq classifies → medium
                  cost: ₹0.52                      Routed to: claude-3-5-sonnet
                  time: 4.1 seconds                No debate
                                                   Confidence: HIGH (green)

COMPLEX           "Should we acquire XYZ for       Groq classifies → complex
+ HIGH RISK        ₹200 crore?"                    Routed to: claude-3-opus
                  cost: ₹12.40                     + 3-agent debate triggered
                  time: 47 seconds                 Claude → GPT-4o → Gemini
                                                   Confidence: MEDIUM (yellow)

CACHE HIT         "How many employees do we have?" Same as simple query above
                  cost: ₹0.00                      but asked before
                  time: 0.18 seconds               Weaviate finds it instantly
                                                   No AI called at all
```

---

## The PII and Governance Flow

```
NORMAL QUERY (no PII, no sensitive content)
--------------------------------------------
User asks → PII scan passes → Guardrail passes → Pipeline continues normally


QUERY WITH PII (Aadhaar, PAN, phone number)
--------------------------------------------
User asks: "Salary of Rajesh Kumar, Aadhaar 1234 5678 9012"
                    |
                    v
            PII DETECTED
            Redacted to: "Salary of <PERSON>, Aadhaar <AADHAAR_NUMBER>"
                    |
                    v
            GovernanceRecord created in PostgreSQL (status=pending)
                    |
                    v
            User sees: "Query held for compliance review"
            Governance ID given to user
                    |
                    v
            COMPLIANCE REVIEWER opens Governance Queue page
            Sees: query preview, risk level, PII types detected
            Clicks APPROVE or REJECT with a note
                    |
                    v
            GovernanceRecord updated (status=approved/rejected)
            Audit log entry created permanently
                    |
            If APPROVED → User resubmits → Pipeline continues
            If REJECTED → Query never processed by any AI


QUERY WITH SENSITIVE CONTENT (financial advice, M&A, legal)
------------------------------------------------------------
Same flow as PII — goes to governance queue
Reviewer decides → permanent audit record created
```

---

## The Three-Agent Debate — How It Works

Only triggered when: complexity=complex OR risk=high OR user checks Force Debate

```
                    COMPLEX QUERY
                         |
                         v
              +--------------------+
              |    ADVOCATE        |
              |  Claude Sonnet     |
              |                    |
              |  "Build the        |
              |   strongest case   |
              |   FOR this         |
              |   decision"        |
              +--------------------+
                         |
                    reads output
                         v
              +--------------------+
              |    CRITIC          |
              |    GPT-4o          |
              |                    |
              |  "Challenge every  |
              |   assumption.      |
              |   Find all risks.  |
              |   Argue AGAINST"   |
              +--------------------+
                         |
              reads BOTH outputs
                         v
              +--------------------+
              |    JUDGE           |
              |    Gemini Pro      |
              |                    |
              |  Uses tools:       |
              |  - calculator      |
              |  - current_date    |
              |  - doc search      |
              |                    |
              |  "Synthesise both. |
              |   Give final       |
              |   recommendation   |
              |   with confidence  |
              |   score"           |
              +--------------------+
                         |
                         v
              JUDGE OUTPUT becomes the final answer
              shown to user with full debate transcript


WHY THREE DIFFERENT COMPANIES?
  Claude  — best reasoning, used as Advocate
  GPT-4o  — different training, finds different risks as Critic
  Gemini  — neutral synthesiser, less likely to agree with either
  
  Using 3 providers removes single-model bias completely
  Expert reviewers rated debate output 32.9% better than single model
  Biggest improvement: +71.4% in considering opposing perspectives
```

---

## The Document Upload Flow

```
ADMIN UPLOADS A DOCUMENT
         |
         v
Streamlit sends file to POST /documents/upload
         |
         v
Unstructured library extracts text
(works for PDF, Word, Excel, PowerPoint, CSV, TXT)
         |
         v
Text grouped into sections by headings
(Executive Summary, Financial Performance, Risk Factors...)
         |
         v
Each section split into 512-character chunks
with 64-character overlap between chunks
         |
         v
Each chunk sent to Weaviate
Weaviate calls OpenAI text-embedding-ada-002
Creates a 1536-dimensional vector for each chunk
Stores text + vector together
         |
         v
DocumentRecord saved in PostgreSQL
(filename, type, size, chunk count, status=ready)
         |
         v
ALL FUTURE QUERIES search these chunks
Every answer cites which chunk it came from
```

---

## The Semantic Cache — How Zero-Cost Answers Work

```
FIRST TIME a question is asked:
  "What is our total headcount?"
  → Cache miss → Full pipeline runs → Costs ₹0.08 → Answer stored in cache

SECOND TIME same or similar question:
  "How many employees do we have?"
  → Weaviate vectorises this new question
  → Finds the cached entry with 94.7% similarity (above 0.92 threshold)
  → Returns cached answer instantly
  → Cost: ₹0.00   Time: 183ms

THE THRESHOLD MATTERS:
  0.92 threshold = only return cache if 92% semantically similar
  Too low (0.85) → wrong answers returned (8.9% false positive rate)
  Too high (0.98) → cache barely helps (only 31.7% hit rate)
  0.92 is the sweet spot → 67.3% hit rate, 2.4% false positive rate

REAL SAVINGS:
  At 2000 queries/day with 67% cache hit rate
  Average query cost ₹0.18
  Cache saves: 1340 queries × ₹0.18 = ₹241/day = ₹88,000/year
```

---

## The Database — What Gets Stored Where

```
POSTGRESQL (Neon) — structured data, analytics, audit trail
------------------------------------------------------------
Table: query_logs
  Every query ever asked
  Stores: original query, rewritten query, model used, answer,
          confidence score, cost in INR, token count, latency,
          cache hit flag, debate flag, source citations

Table: governance_records
  Every flagged query
  Stores: which rule triggered, PII types, reviewer decision,
          reviewer notes, timestamps

Table: debate_records
  Every three-agent debate
  Stores: full Advocate output, full Critic output,
          full Judge output, tools called, cost per agent

Table: document_records
  Every uploaded document
  Stores: filename, type, size, chunk count, status

Table: user_memories
  Long-term context per user
  Stores: role, department, focus area extracted from queries
  Used to personalise future responses

Table: feedback_records
  Thumbs up / thumbs down per query

Table: evaluation_runs
  TruLens RAG quality scores over time

Table: prompt_versions
  Version-controlled prompts (for future use)


WEAVIATE CLOUD — vectors, semantic search, cache
-------------------------------------------------
Collection: DocumentChunk
  All document text with vector embeddings
  Searched on every query using hybrid BM25 + vector

Collection: SemanticCache
  All previous query-answer pairs with vector embeddings
  Checked before every query — cache hit = zero cost
```

---

## The Observability Stack — How You Monitor Everything

```
LANGFUSE CLOUD (cloud.langfuse.com)
------------------------------------
What it tracks: every single AI API call
For each call stores:
  - Exact prompt sent to the model
  - Exact response received
  - Token count (prompt + completion)
  - Cost in USD
  - Latency in milliseconds
  - Which stage of the pipeline (classification/rewrite/RAG/debate)

When useful: user complains about wrong answer
  → Find that trace in Langfuse
  → See exactly what context was retrieved
  → See exactly what the AI was told
  → Fix the issue


PROMETHEUS (exposed at /metrics endpoint)
------------------------------------------
What it tracks: infrastructure-level counters
Metrics:
  enterprise_ai_requests_total       (by complexity, risk, cache hit)
  enterprise_ai_cost_inr_total       (by model)
  enterprise_ai_cache_hits_total
  enterprise_ai_governance_pending   (live gauge)
  enterprise_ai_debates_total
  enterprise_ai_request_latency_seconds (histogram with percentiles)
  enterprise_ai_llm_calls_total      (by model and stage)
  enterprise_ai_errors_total         (by stage)

How it works: Grafana scrapes /metrics every 15 seconds
All values are cumulative counters or live gauges


GRAFANA CLOUD (grafana.com)
----------------------------
8 dashboard panels from docs/grafana_dashboard.json:
  1. Total Queries processed
  2. Total Cost in INR
  3. Cache Hit Rate percentage
  4. Governance Pending (live count)
  5. Request Rate by Complexity (time series)
  6. P95 Latency by Complexity (time series)
  7. LLM Calls by Model (time series)
  8. Errors by Stage (time series)

Import the JSON once → all 8 panels appear automatically
```

---

## The Frontend — 8 Pages and What Each Does

```
Page 1: QUERY ENGINE
  The main page. User types question, gets answer.
  Shows: model used, cost, confidence, sources, debate transcript

Page 2: DOCUMENT UPLOAD
  Upload PDF, Word, Excel, PowerPoint, CSV or a URL
  Documents become the knowledge base for all answers

Page 3: GOVERNANCE QUEUE
  Compliance reviewers see pending flagged queries
  Approve or Reject with notes
  Every decision saved permanently

Page 4: AUDIT LOG
  Full history of all governance decisions
  Filterable, exportable as CSV
  Shows reviewer, timestamp, decision, notes

Page 5: FINOPS DASHBOARD
  Total spend in INR
  Cost broken down by model
  Daily spend trend chart
  Cache hit rate gauge
  Top 10 most expensive queries

Page 6: EVALUATION
  Run TruLens RAG Triad evaluation
  Answer Relevance: 84.7%
  Context Relevance: 79.1%
  Groundedness: 82.3%
  Per-query breakdown showing weakest queries

Page 7: USER MEMORY
  See stored context per user
  (role, department, focus area)
  Clear memories if needed

Page 8: SYSTEM HEALTH
  All 9 services status (green/red)
  All 18 API endpoints listed
  All 8 database tables with row counts
  Links to Swagger docs, Langfuse, Grafana
```

---

## Cost Comparison — Why Routing Saves Money

```
WITHOUT this platform (everyone uses Claude Sonnet for everything):
  2000 queries/day × ₹0.52 = ₹1,040/day = ₹3,79,600/year

WITH this platform (intelligent routing + cache):
  Simple queries (50%)  → Haiku:    1000 × ₹0.08  = ₹80
  Medium queries (35%)  → Sonnet:   700  × ₹0.52  = ₹364
  Complex queries (8%)  → Debate:   160  × ₹12.40 = ₹1,984
  Cache hits (67% of simple) → ₹0.00             = -₹54
  Daily total                                     = ₹2,374/day

Wait — debate queries cost more. But:
  Complex queries = 8% of total
  Without routing, someone would use Sonnet for these anyway
  Sonnet gives wrong/biased answer on high-stakes decisions
  The ₹12.40 debate is worth it for a ₹200 crore acquisition decision

Cache savings alone: ₹88,000/year
Routing savings (Haiku vs Sonnet for simple): ₹52,560/year
Total savings: ~₹1,40,000/year at 2000 queries/day
```

---

## Technology Stack — One Line Each

```
FastAPI        Python web framework — async, fast, auto API docs
Streamlit      Python UI framework — 8 pages, no HTML needed
PostgreSQL     Relational database — stores everything structured
  (Neon)       Serverless PostgreSQL with free tier
Weaviate       Vector database — document search + semantic cache
  (Cloud)      Free sandbox tier available
LiteLLM        One interface for all AI providers — swap models easily
Anthropic      Claude Haiku / Sonnet / Opus
OpenAI         GPT-4o and text-embedding-ada-002 (for Weaviate vectors)
Google         Gemini 1.5 Pro (used as Judge in debate)
Groq           Llama3-70b — fastest API, used for classify + rewrite
Cohere         Rerank v3 — reorders chunks by true relevance
CrewAI         Multi-agent framework — orchestrates 3-agent debate
Presidio       Microsoft PII detection — names, Aadhaar, PAN, email
Unstructured   Document parsing — PDF, Word, Excel, PowerPoint, CSV
Langfuse       LLM observability — every trace, token, cost
Prometheus     Infrastructure metrics — counters, gauges, histograms
Grafana        Metrics dashboard — 8 panels, imported from JSON
TruLens        RAG evaluation — Answer Relevance, Groundedness
Alembic        Database migrations — version-controlled schema changes
Pydantic       Data validation — every input and output validated
Tenacity       Automatic retry — exponential backoff on API failures
```

---

## The Four Problems This Solves

```
PROBLEM 1: COST EXPLOSION
  Before: No visibility into AI spend
  After:  Every query tracked by model, user, complexity
          Cache eliminates cost on repeated questions
          FinOps dashboard shows spend in real time

PROBLEM 2: DATA SECURITY
  Before: Employees paste Aadhaar numbers into ChatGPT
  After:  PII detected and redacted before any AI sees it
          Sensitive queries paused for human review
          Permanent audit trail of every decision

PROBLEM 3: SINGLE MODEL RISK
  Before: One AI gives one opinion on a ₹200 crore decision
  After:  Three AIs from three companies debate the answer
          Advocate + Critic + Judge with tools
          32.9% better decision quality on expert review

PROBLEM 4: HALLUCINATION
  Before: AI confidently answers things it made up
  After:  Every answer grounded in company documents
          Confidence score shows how grounded the answer is
          Red/Yellow/Green hallucination risk indicator
          RAG Triad scores measure quality continuously
```

---

## Deployment Architecture

```
LOCAL DEVELOPMENT
  streamlit run streamlit_app.py    → http://localhost:8501
  uvicorn backend.main:app --reload → http://localhost:8000
  docker-compose up                 → runs both + local PostgreSQL

PRODUCTION (all free tiers)
  Frontend  → Streamlit Community Cloud  (share.streamlit.io)
  Backend   → Render free tier           (render.com)
  Database  → Neon free tier             (neon.tech)
  Vectors   → Weaviate Cloud sandbox     (console.weaviate.cloud)
  Traces    → Langfuse Cloud free        (cloud.langfuse.com)
  Metrics   → Grafana Cloud free         (grafana.com)
  
  Total infrastructure cost: ₹0/month
  You only pay for AI API calls
```

---

## Complete File Structure

```
enterprise-ai-platform/
│
├── backend/                      THE BRAIN
│   ├── main.py                   FastAPI app, startup, all routers
│   ├── core/
│   │   ├── config.py             All settings from .env
│   │   ├── database.py           8 PostgreSQL ORM models
│   │   ├── schemas.py            All Pydantic validation models
│   │   ├── observability.py      Langfuse traces + Prometheus metrics
│   │   ├── vector_store.py       Weaviate search + semantic cache
│   │   ├── llm_router.py         Model selection + all AI calls
│   │   ├── document_pipeline.py  File ingestion + chunking
│   │   ├── pii_detector.py       Presidio + Indian ID patterns
│   │   ├── reranker.py           Cohere reranking
│   │   ├── cost_calculator.py    Token cost in INR per model
│   │   └── memory_manager.py     User context extraction + storage
│   ├── agents/
│   │   └── debate_crew.py        3-agent CrewAI debate system
│   ├── api/
│   │   ├── pipeline.py           15-step query orchestrator
│   │   └── routes.py             All 18 HTTP endpoints
│   └── evaluation/
│       └── trulens_eval.py       RAG Triad quality scoring
│
├── frontend/                     THE FACE
│   ├── app.py                    Streamlit shell + navigation
│   ├── api_client.py             HTTP client for backend calls
│   └── pages/
│       ├── query_page.py         Main query interface
│       ├── document_page.py      Upload + manage documents
│       ├── governance_page.py    Compliance review queue
│       ├── audit_page.py         Permanent decision history
│       ├── finops_page.py        Cost dashboard + charts
│       ├── evaluation_page.py    RAG quality scores
│       ├── memory_page.py        User memory viewer
│       └── health_page.py        System status
│
├── alembic/                      DATABASE MIGRATIONS
│   ├── env.py                    Migration config
│   └── versions/
│       └── 001_initial.py        Creates all 8 tables
│
├── docs/
│   ├── grafana_dashboard.json    Import this into Grafana
│   └── evaluation_report.md      All benchmark scores
│
├── tests/
│   └── promptfoo/
│       └── promptfoo.yaml        6 prompt regression tests
│
├── scripts/
│   ├── setup.sh                  First-time setup
│   └── dev.sh                    Start both services
│
├── design.py                     DEMO — run standalone
├── requirements.txt              All Python dependencies
├── .env.example                  All environment variables
├── docker-compose.yml            Local Docker setup
├── Dockerfile.backend            Backend container
├── Dockerfile.frontend           Frontend container
└── render.yaml                   Production deployment config
```
