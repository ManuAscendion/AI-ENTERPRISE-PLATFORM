# Enterprise AI Decision Intelligence Platform — Complete End-to-End Explanation

Everything in this document is written so that after reading it once, you can explain any file, any function, any flow, any use case, and any design decision to any interviewer at any level.

---

## PART 1 — WHAT IS THIS PLATFORM AND WHY DOES IT EXIST

This is a production-ready enterprise AI system built for companies that want to use AI for internal decision-making but face four real problems that every enterprise hits when they start using AI at scale.

Problem one: Cost explosion. When employees start using ChatGPT or Claude directly, there is no visibility into spend. No one knows which team is spending what, which queries are expensive, or whether the same question is being asked fifty times a day and being charged fifty times. This platform solves that by routing every query through the cheapest model that can still answer it correctly, by caching repeated questions so they cost zero the second time, and by showing cost per query per model per day in a FinOps dashboard.

Problem two: Data security. Employees paste sensitive data — customer names, Aadhaar numbers, PAN card numbers, salary figures, merger details — into AI prompts. That data goes to OpenAI or Anthropic's servers. This platform solves that by scanning every query before it reaches any AI, redacting PII using Microsoft Presidio, and flagging sensitive queries to a human reviewer before they get processed.

Problem three: Single-model risk. Using one AI for a decision worth crores of rupees is like asking one consultant for a decision that affects the whole company. This platform solves that by running a three-agent debate for complex or high-risk queries — one AI argues for, one AI argues against, and a third AI synthesises both and gives a final recommendation.

Problem four: Hallucination. AI models confidently answer things they do not actually know. This platform solves that by making every answer grounded in your uploaded company documents, by showing a confidence score based on how much of the answer is actually traceable to the documents, and by labeling every response with a hallucination risk level (green, yellow, red).

---

## PART 2 — THE FOLDER STRUCTURE AND WHY IT IS ORGANISED THIS WAY

```
enterprise-ai-platform/
├── backend/          FastAPI Python API — all business logic lives here
│   ├── core/         Reusable modules: config, database, AI calls, PII, vector search
│   ├── agents/       CrewAI multi-agent debate system
│   ├── api/          HTTP route handlers and the query pipeline
│   └── evaluation/   TruLens RAG evaluation
├── frontend/         Streamlit web UI — 8 pages
│   └── pages/        One file per UI page
├── alembic/          Database migration scripts
├── tests/            Prompt regression tests
├── docs/             Grafana dashboard JSON
├── scripts/          Shell scripts for setup and running
└── config files      .env.example, docker-compose.yml, render.yaml, etc.
```

The separation between backend and frontend is intentional. The backend is a pure API — it knows nothing about Streamlit. The frontend is a pure UI — it knows nothing about databases. They communicate over HTTP. This means you could replace the Streamlit frontend with a React app tomorrow and the backend would not change at all. It also means in production you can deploy them to completely different servers.

---

## PART 3 — EVERY SINGLE FILE EXPLAINED

### ROOT LEVEL FILES

**.env.example**

This is a template for all environment variables. It is not the actual secrets file — it is the example that developers copy to create their own .env file. Every API key, database URL, and configuration value the application needs is listed here with comments explaining where to get each value. For example ANTHROPIC_API_KEY says to get it from console.anthropic.com using your own account. DATABASE_URL says to get the asyncpg connection string from Neon. WEAVIATE_URL and WEAVIATE_API_KEY say to get them from the Weaviate Cloud console. LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY say to get them from cloud.langfuse.com. CACHE_SIMILARITY_THRESHOLD defaults to 0.92 which means a cached answer is only returned if the new query is at least 92% semantically similar to the cached query. BACKEND_URL is used by Streamlit to know where to send HTTP requests — http://localhost:8000 in development, your Render URL in production.

**.gitignore**

Tells Git what not to commit. The important entries are: .env (never commit real API keys), venv/ (the Python virtual environment is not committed, each developer runs pip install themselves), uploads/ (user-uploaded documents are not committed), __pycache__/ and *.pyc (Python bytecode is generated automatically and never committed), and .streamlit/secrets.toml (the Streamlit Cloud secrets file).

**requirements.txt**

Lists every Python library the project needs with exact version numbers. Pinned versions matter in production because library updates can break things. The key libraries grouped by purpose are:

FastAPI and uvicorn for the web server. FastAPI is chosen over Flask because it is asynchronous (handles many concurrent requests efficiently), has automatic API documentation at /docs, and uses Pydantic for automatic request/response validation.

asyncpg and SQLAlchemy for the database. asyncpg is the async PostgreSQL driver. SQLAlchemy is the ORM that lets you write Python objects instead of raw SQL. The asyncio variant of SQLAlchemy is used so database calls do not block the event loop.

alembic for database migrations. When you need to add a column or create a new table, you write a migration script and run alembic upgrade head. This tracks exactly what state the database is in.

weaviate-client version 4.6.1 for the vector database. The v4 client has a different API than v3 — the connection method is weaviate.connect_to_weaviate_cloud() and collections are accessed via client.collections.get().

litellm for calling any LLM with one interface. Instead of having separate code for calling Claude, GPT-4o, and Gemini, you call litellm.completion() and pass the model name as a string like "claude-3-5-sonnet-20241022" or "groq/llama3-70b-8192".

anthropic, openai, google-generativeai, groq are the underlying provider SDKs that litellm uses internally.

crewai and crewai-tools for the multi-agent debate system. CrewAI orchestrates multiple AI agents working on tasks sequentially or in parallel.

presidio-analyzer and presidio-anonymizer for PII detection. Microsoft Presidio is an open-source library that identifies and redacts personally identifiable information.

spacy for the NLP model that Presidio uses. The en_core_web_sm model must be downloaded separately using python -m spacy download en_core_web_sm.

unstructured for document parsing. This library can extract text from PDF, Word, Excel, PowerPoint, CSV, and many other formats using a single unified API call.

cohere for the reranking step. Cohere Rerank v3 reorders retrieved document chunks by their actual relevance to the query.

pydantic and pydantic-settings for data validation. Every piece of data that enters or leaves the system is validated against a Pydantic model.

langfuse for LLM observability. Every AI call is traced with inputs, outputs, token counts, costs, and latency.

prometheus-client for infrastructure metrics. Counters and histograms track request rates, error rates, latency, and cost at the infrastructure level.

trulens-eval for RAG quality evaluation. Provides three metrics: answer relevance, context relevance, and groundedness.

streamlit for the frontend. Plotly for charts. Pandas for data manipulation in the frontend.

tenacity for automatic retry with exponential backoff. If a LLM API call fails due to rate limiting, tenacity retries it automatically.

**streamlit_app.py** (root level)

This is the entry point for Streamlit Cloud deployment. Streamlit Cloud looks for a Python file at the root of the repository and runs it with streamlit run. This file simply adds the project root to the Python path and imports and calls the main function from frontend/app.py. Without this file, Streamlit Cloud would not know where to start.

**Procfile**

Used by Render and Heroku to know what command to run to start the application. Contains: web: uvicorn backend.main:app --host 0.0.0.0 --port $PORT. The $PORT is provided by the hosting platform at runtime.

**render.yaml**

Configuration file that tells Render how to deploy the backend automatically. Specifies the build command (pip install -r requirements.txt && python -m spacy download en_core_web_sm), the start command (uvicorn backend.main:app --host 0.0.0.0 --port $PORT), the health check path (/health), and all environment variables that need to be set in the Render dashboard. The sync: false on each environment variable means the value is not stored in this file — it must be set manually in the Render dashboard because it contains secrets.

**docker-compose.yml**

Defines a local development environment with three services. The backend service builds from Dockerfile.backend, exposes port 8000, and reads environment variables from .env. The frontend service builds from Dockerfile.frontend, exposes port 8501, and sets BACKEND_URL to http://backend:8000 (using Docker's internal DNS to reach the backend container by name). The postgres service uses the official PostgreSQL 15 Alpine image — this is only for local development, production uses Neon's managed PostgreSQL. The volumes section defines a named volume postgres_data so the database persists across container restarts.

**Dockerfile.backend**

Builds the backend container. Starts from python:3.11-slim. Installs system libraries including libmagic1 (needed by unstructured to detect file types), poppler-utils (needed to extract text from PDFs), tesseract-ocr (OCR for scanned PDFs), and libpq-dev (PostgreSQL client library). Copies requirements.txt and runs pip install before copying the application code — this is intentional because Docker caches layers, so if only application code changes, the expensive pip install layer is reused. Downloads the spaCy model. The CMD runs uvicorn with 2 workers.

**Dockerfile.frontend**

Builds the frontend container. Much lighter than the backend — only installs streamlit, plotly, httpx, and pandas. The frontend does not need the heavy AI and document processing libraries.

**alembic.ini**

The configuration file for Alembic database migrations. The most important setting is script_location = alembic which tells Alembic where to find migration scripts. The sqlalchemy.url setting is overridden at runtime by alembic/env.py using the DATABASE_URL_SYNC environment variable. The logging configuration ensures Alembic's own output goes to the console.

**README.md**

The project documentation. Explains the four problems the platform solves, the 15-step pipeline, the technology stack, how to get started, all environment variables with where to get each value, the folder structure, what each Streamlit page does, how to deploy to Render and Streamlit Cloud, how to set up Grafana, how to run Promptfoo tests, and estimated costs. This is what someone reads first when they see the project.

---

### THE ALEMBIC FOLDER

**alembic/env.py**

The Alembic environment configuration. This is what runs when you execute alembic upgrade head. It does four things. First, it adds the project root to sys.path so Python can find the backend modules. Second, it imports Base from backend.core.database — this is how Alembic knows about all the database models. Third, it reads DATABASE_URL_SYNC from the environment and sets it as the SQLAlchemy URL — this overrides the placeholder value in alembic.ini. Fourth, it defines run_migrations_offline() for cases where there is no live database connection, and run_migrations_online() for the normal case.

**alembic/script.py.mako**

A template file used by Alembic when auto-generating new migration files. When you run alembic revision --autogenerate -m "add column xyz", Alembic uses this template to create the new Python file with the correct structure. You generally never edit this file.

**alembic/versions/001_initial.py**

The first and only migration. This creates all eight database tables in the correct order (parent tables before child tables because of foreign key constraints). The order is: query_logs first (no dependencies), then governance_records (references query_logs), then debate_records (references query_logs), then document_records (standalone), then user_memories (standalone), then feedback_records (references query_logs), then evaluation_runs (standalone), then prompt_versions (standalone). The upgrade() function creates all tables. The downgrade() function drops them all in reverse order. Every column definition here exactly matches the ORM model in database.py — if they do not match, alembic upgrade head creates columns with the wrong names and the ORM breaks.

---

### BACKEND/CORE — THE HEART OF THE SYSTEM

**backend/core/config.py**

Single source of truth for all configuration. Uses pydantic-settings BaseSettings which automatically reads values from environment variables and the .env file. The @lru_cache() decorator on get_settings() means the settings object is created exactly once — the first time it is called — and then the same object is returned every subsequent call. This means environment variables are read once at startup, not on every request. The settings singleton is imported and used by every other module: from backend.core.config import settings.

All variables have sensible defaults except the API keys which default to empty string. This means the application starts without crashing if a key is missing — it will only fail when it actually tries to call that API. This is intentional: you can run the application with only some keys configured and the features that require missing keys will fail gracefully.

**backend/core/database.py**

Defines the database connection and all eight ORM models. The engine is created using SQLAlchemy's create_async_engine with pool_pre_ping=True which tests the connection before using it from the pool (prevents "connection was reset" errors with Neon's serverless PostgreSQL which closes idle connections). pool_size=10 and max_overflow=20 means up to 30 simultaneous database connections.

AsyncSessionLocal is an async session factory. The get_db() function is a FastAPI dependency — when a route function has db: AsyncSession = Depends(get_db) in its parameters, FastAPI calls get_db() to get the database session, yields it to the route function, commits the transaction on success, and rolls back on exception.

The eight ORM models:

QueryLog is the central audit table. Every query ever made, successful or not, gets a row here. It stores the original query, the rewritten query, complexity classification, risk level, debate flag, which model was used, whether a fallback was needed, the final answer, source citations (as JSON), confidence score, hallucination risk level, whether it was a cache hit, token counts, cost in INR, the model-level cost breakdown (as JSON), and latency. This table is the source of truth for the FinOps dashboard, audit trail, and query history.

GovernanceRecord is created when a query is flagged as high-risk before any AI processes it. It stores which query triggered the flag, what rule was triggered, whether PII was detected and what types, the current status (pending/approved/rejected), and when a reviewer acted on it with what decision and notes.

DebateRecord stores the full output of all three debate agents for a query. Linked to QueryLog by query_id. Stores the output text, model name, token estimates, and cost for each agent (Advocate, Critic, Judge), plus which tools the Judge called.

DocumentRecord stores metadata about uploaded documents. Tracks filename, file type, size, how many chunks were created, which Weaviate collection they went into, upload status (processing/ready/failed), and any error messages.

UserMemory stores extracted user context that persists across sessions. Each row is one key-value pair per user — for example user_id="user_001", memory_key="role", memory_value="cfo".

FeedbackRecord stores thumbs up/down feedback on individual responses. Rating is 1 for positive, -1 for negative.

EvaluationRun stores the results of a TruLens evaluation run — aggregate scores for all three metrics and the per-query detail as JSON.

PromptVersion is a prompt management table. Not actively used in the current pipeline but exists for teams that want to version their prompts in the database rather than in code.

create_all_tables() uses SQLAlchemy's metadata.create_all to create any missing tables. This is called at startup as a convenience in development — it is idempotent (safe to run multiple times). In production you use alembic upgrade head instead.

**backend/core/schemas.py**

Every piece of data in the system is validated by a Pydantic model defined in this file. This is critical because it means if the AI returns malformed JSON, or if the frontend sends an invalid request, the application raises a clear validation error rather than silently doing something wrong.

The enums (ComplexityLevel, RiskLevel, GovernanceStatus, HallucinationRisk) ensure that only valid values can exist in the system — a risk level can only be "low", "medium", or "high", never "HIGH" or "risky".

ClassificationResult is what comes back from the Groq function-calling API call. It contains complexity, complexity_score, risk_level, risk_categories (a list of strings like ["financial", "legal"]), domain, debate_required, requires_governance_review, and reasoning. Every field is validated — complexity_score must be between 0.0 and 1.0.

QueryRequest is what the frontend sends to POST /query. Contains the query text (minimum 3 characters, maximum 4000), session_id, user_id, force_debate flag (bypass complexity threshold and always run debate), and force_fresh flag (bypass semantic cache).

QueryResponse is what the backend sends back. Contains query_id, original_query, final_answer, sources (list of SourceCitation), confidence_score, hallucination_risk, cache_hit flag, debate_triggered flag, the full DebateResult if debate ran, classification, routing decision, cost_breakdown (list of CostRecord), total_cost_inr, latency_ms, models_used, governance_required flag, and governance_id if the query was paused.

CostRecord tracks cost for one LLM call. Contains model name, prompt_tokens, completion_tokens, total_tokens, cost_usd, cost_inr, and stage (which step in the pipeline this call was for).

DebateResult contains three AgentOutput objects (advocate, critic, judge) plus the final_recommendation text from the Judge.

GovernanceItem, GovernanceAction, AuditLogEntry are the schemas for the governance API endpoints.

FinOpsSummary contains all the aggregated cost data for the dashboard — total_cost_inr, total_queries, cache_hit_rate, cost_saved_by_cache_inr, cost_by_model (dict), cost_by_day (list of date/cost pairs), avg_cost_per_query_inr, and top_expensive_queries.

EvaluationRunResponse contains the run_id, total_queries, three average scores, and a list of EvalResult objects (one per query).

**backend/core/observability.py**

Two separate concerns handled in one file: Langfuse for LLM-level tracing and Prometheus for infrastructure-level metrics.

For Langfuse: The Langfuse client is created at module load time. If LANGFUSE_PUBLIC_KEY or LANGFUSE_SECRET_KEY are empty, LANGFUSE_ENABLED is set to False and a NoOpTrace class is used instead. NoOpTrace has all the same methods as a real Langfuse trace but they do nothing. This means you can run the entire system without Langfuse configured and it will not break — traces just will not be recorded. get_trace() creates a new trace for each query. trace_llm_call() creates a generation span inside that trace with the model name, truncated input and output, token counts, and cost. flush_langfuse() is called at shutdown to ensure all buffered traces are sent.

For Prometheus: Eight metrics are defined. REQUEST_COUNT is a Counter labeled by complexity, risk_level, and cache_hit — it counts total queries. REQUEST_LATENCY is a Histogram labeled by complexity with buckets from 0.5 seconds to 60 seconds — it tracks how long queries take. LLM_CALL_COUNT is a Counter labeled by model and stage — counts individual LLM API calls. LLM_TOKEN_COUNT is a Counter labeled by model and token_type (prompt or completion). LLM_COST_INR is a Counter labeled by model — accumulates total cost per model. CACHE_HIT_COUNT counts how many times the semantic cache served a response. GOVERNANCE_PENDING is a Gauge (a value that goes up and down) showing how many queries are currently in the review queue. DEBATE_TRIGGER_COUNT counts how many debates have been run. ERROR_COUNT is a Counter labeled by stage — counts failures at each pipeline step.

The helper functions record_request(), record_llm_call(), and record_error() are called from pipeline.py to update these metrics. get_metrics_response() returns the metrics in Prometheus format to be scraped by Grafana via the /metrics endpoint.

**backend/core/cost_calculator.py**

A simple but critical module. The PRICING_USD dictionary maps model names to their input and output prices per 1000 tokens. The USD_TO_INR conversion factor (83.5) converts to Indian rupees. calculate_cost() takes a model name, prompt token count, and completion token count and returns (cost_usd, cost_inr). _get_pricing() does fuzzy matching so "claude-3-5-sonnet-20241022" matches the key "claude-3-5-sonnet-20241022" exactly, but also if someone passes just "sonnet" it will find a partial match. extract_tokens_from_litellm() pulls token counts out of a LiteLLM response dictionary — it handles both cases where usage is a dict and where it is an object with attributes.

The reason this module exists separately rather than being inline in llm_router.py is that cost calculation is needed in three different places: the main pipeline, the debate agents, and the evaluation runner. One module, used everywhere.

**backend/core/pii_detector.py**

Two distinct capabilities: PII detection/redaction and guardrail checking.

For PII detection: The Presidio analyzer and anonymizer are created lazily (only when first needed, not at import time) because they are heavy objects that load the spaCy model. The NLP engine is configured to use the en_core_web_sm spaCy model. Three regex patterns handle Indian-specific identifiers that Presidio does not know about: AADHAAR_PATTERN matches 12-digit numbers with optional spaces in groups of 4, PAN_PATTERN matches the format AAAAA9999A (five uppercase letters, four digits, one uppercase letter), and INDIAN_PHONE matches mobile numbers with optional +91 or 0 prefix. scan_and_redact() first applies the regex patterns to catch Indian IDs, then sends the result through Presidio for standard PII (names, email addresses, credit cards, IBAN codes, IP addresses, locations). The Presidio anonymizer replaces detected entities with tokens like REDACTED. The function returns a PIIResult with has_pii flag, list of entity types found, the redacted text, and entity count. If Presidio fails (for example spaCy model not downloaded), the function catches the exception and continues with just the regex results.

For guardrail checking: check_guardrails() applies three sets of regex patterns against the query text. FINANCIAL_ADVICE_PATTERNS catch phrases like "should i buy", "should i sell", "stock recommendation", "guaranteed return". LEGAL_PATTERNS catch "legal advice", "am i liable", "can i sue", "lawsuit". SENSITIVE_FINANCIAL_PATTERNS catch phrases suggesting merger/acquisition details with dollar amounts. The function returns (is_safe, triggered_rules). If is_safe is False, the query goes to the governance queue.

**backend/core/llm_router.py**

This is the module that talks to all AI models. Four main responsibilities.

First responsibility — model tier configuration: MODEL_TIERS maps complexity levels to model choices. Simple queries go to claude-3-haiku-20240307 (cheapest, fastest) with fallback to gpt-4o-mini. Medium queries go to claude-3-5-sonnet-20241022 with fallback to gpt-4o. Complex queries go to claude-3-opus-20240229 (most powerful, most expensive) with fallback to gpt-4o. Classification always uses groq/llama3-70b-8192 regardless of query complexity — Groq is chosen for classification because it is the fastest API available (returns in under a second) and the cheapest.

Second responsibility — function calling classification: CLASSIFICATION_FUNCTION defines the JSON schema for the function call. This is sent to Groq's API as a tool definition. The model is forced to call this function (tool_choice is set to require it) so it cannot give a free-form text response — it must return structured JSON matching the schema exactly. classify_query() makes this API call, extracts the tool call arguments from the response, constructs a ClassificationResult, calculates the cost, and returns both. The @retry decorator from tenacity means if the API call fails (rate limit, network error), it retries up to 3 times with exponential backoff starting at 1 second.

Third responsibility — query rewriting: rewrite_query() sends the original query to Groq with a system prompt instructing it to produce a concise, keyword-rich search query optimised for vector database retrieval. For example "what did we decide about budget cuts last quarter" might become "Q4 budget reduction decisions cost cutting measures". This rewritten query is used for Weaviate hybrid search — the original query is used for the final AI answer generation. Temperature is 0 for deterministic results.

Fourth responsibility — RAG answer generation: generate_rag_answer() builds a context string from the top document chunks (each with document name and section label), builds a memory string from stored user memories, constructs a system prompt instructing the AI to answer ONLY from the provided context and to cite sources, and calls the primary model. If the primary model fails, it tries each model in the fallback chain in order. Returns the answer text, cost record, and the model that actually answered. calculate_confidence_score() is a heuristic — it counts what fraction of answer sentences have significant word overlap with the retrieved context. High overlap means the answer is grounded in documents (low hallucination risk). Low overlap means the AI is adding things not in the context (high hallucination risk).

build_routing_decision() maps a ClassificationResult to a RoutingDecision — it just looks up the model tier and returns a RoutingDecision object with primary model and fallback chain.

**backend/core/vector_store.py**

The Weaviate wrapper. Uses a module-level singleton pattern — _client is a global variable that holds the Weaviate connection. get_weaviate_client() checks if the client exists and is connected, creates it if not. This means all code that needs Weaviate calls get_weaviate_client() and gets the same connection object.

Two Weaviate collections are used. DOCUMENT_COLLECTION ("DocumentChunk") stores document chunks with properties for document_name, document_id, section, content, chunk_index, user_id, and file_type. The vectorizer is text2vec_openai which means Weaviate automatically calls OpenAI's text-embedding-ada-002 to create vectors for each chunk when it is inserted, and for each query when searching. CACHE_COLLECTION ("SemanticCache") stores query-answer pairs with properties for original_query, cached_answer, sources_json, confidence_score, and query_id.

ensure_collections() is called at startup. It lists existing collections and only creates ones that do not exist yet — idempotent.

upsert_document_chunks() uses Weaviate's batch insertion API. collection.batch.dynamic() automatically manages batch size for optimal throughput.

hybrid_search() is the most important function in this module. It calls collection.query.hybrid() which internally runs two searches in parallel: a vector similarity search (find chunks semantically similar to the query) and a BM25 keyword search (find chunks containing the exact words in the query). The alpha=0.5 parameter means the scores from both searches are weighted equally. fusion_type=HybridFusion.RELATIVE_SCORE normalises the scores before combining them. The filter parameter optionally restricts results to chunks from a specific user — this is important so User A cannot see User B's uploaded documents. The function returns a list of dicts with chunk properties plus chunk_id (the Weaviate UUID) and relevance_score.

delete_document_chunks() uses Weaviate's filter-based batch delete to remove all chunks with a matching document_id.

cache_lookup() uses near_text search (pure vector similarity, not hybrid) on the SemanticCache collection. The certainty=threshold parameter means only return results where the vector similarity meets the threshold. If a result is found but its certainty is below the threshold, it returns None. The sources_json string is parsed back into a list.

cache_store() inserts a query-answer pair into SemanticCache. Weaviate automatically vectorises the original_query text so future similar queries can find it.

close_client() is called at shutdown to cleanly close the Weaviate connection.

**backend/core/document_pipeline.py**

Handles getting text out of uploaded files and into Weaviate.

SUPPORTED_TYPES is the set of file extensions the system accepts: .pdf, .docx, .doc, .xlsx, .xls, .pptx, .ppt, .csv, .txt, .md.

_extract_elements() uses Unstructured's partition() function. Unstructured detects the file type automatically (or uses the file extension), extracts all text elements, and returns them as a list of element objects. Each element has a text attribute and a category attribute. Category can be "Title", "Header", "NarrativeText", "ListItem", "Table", "Image", etc. The file must be written to a temporary file on disk because Unstructured requires a file path, not bytes in memory.

_chunk_text() splits a long text string into overlapping chunks. With CHUNK_SIZE=512 and CHUNK_OVERLAP=64, if a section is 1000 characters long, it produces chunks at positions 0-512, 448-960, 896-1408, etc. The overlap ensures context is not lost at chunk boundaries. MAX_CHUNKS=2000 prevents a single massive document from creating too many chunks.

ingest_document() is the main function. It calls _extract_elements() to get text elements, then groups them into sections by treating Title and Header elements as section boundaries. For example if a PDF has headings "Executive Summary", "Financial Performance", "Risk Factors", those become three sections. Each section's text is chunked separately. The chunk objects include document_name, document_id, section title, content, chunk_index, user_id, and file_type. All chunks are sent to upsert_document_chunks() which writes them to Weaviate. Returns (chunk_count, list_of_errors). If extraction completely fails, it tries to read the file as plain text as a fallback.

ingest_url() fetches a URL using httpx, then calls ingest_document() with the downloaded bytes. The filename is derived from the URL's last path segment.

**backend/core/reranker.py**

Cohere Rerank v3 wrapper. Uses the same singleton pattern as vector_store.py — one Cohere client created lazily and reused.

rerank_chunks() takes the query, the list of chunks from Weaviate (up to 10), and top_n (how many to return after reranking, default 5). It sends the query and the content of all chunks to Cohere's rerank endpoint. Cohere's model reads the actual semantic relationship between the query and each chunk and assigns a relevance score. This is more accurate than the vector similarity score from Weaviate because it considers the full context of both query and document. The function adds a rerank_score to each chunk dict and returns them in relevance order.

Why reranking matters: Vector similarity searches find chunks that are about the same topic, but reranking finds chunks that actually answer the specific question. "What is our Q3 revenue?" and "What are the risks of revenue concentration?" might retrieve similar chunks by vector search, but reranking would correctly score different chunks as most relevant for each.

If Cohere is not configured or the API call fails, the function falls back to sorting by the original vector relevance_score and returning top_n that way.

**backend/core/memory_manager.py**

Long-term user memory using pattern matching. MEMORY_PATTERNS is a list of four pattern groups: role, department, company, and focus_area. Each group has a list of regex patterns.

For role extraction: "I am a senior engineer" matches the pattern r"i am (?:a |an |the )?(.+?)(?:\.|$| at | in )" and captures "senior engineer". "As the CFO I am responsible" matches r"as (?:a |an |the )(.+?)(?:,|\.|$| i )" and captures "CFO".

extract_memories_from_text() runs all patterns against the lowercase query text and returns a dict of found key-value pairs. Only values between 2 and 80 characters are stored — this filters out accidental matches that are too short or too long.

store_memories() upserts memory rows. It queries for an existing row with the same user_id and memory_key. If found, it updates the value. If not found, it creates a new UserMemory row.

get_user_memories() returns all memory rows for a user as a list of dicts.

process_query_for_memory() is called on every query. It extracts any memories from the query text and stores them if found. This runs silently — the user does not know their context is being remembered.

---

### BACKEND/AGENTS

**backend/agents/debate_crew.py**

The three-agent debate system using CrewAI. This is what makes the platform unique — instead of trusting one AI's answer on a complex or high-stakes question, three different AIs with different instructions debate the question.

Three custom tools are defined for the Judge agent. CalculatorTool takes a mathematical expression string and evaluates it safely — it only allows the characters 0-9, +, -, *, /, (, ), ., %, and space, preventing any code injection. CurrentDateTool returns today's date in ISO format. DocumentSearchTool calls hybrid_search() from vector_store.py to retrieve additional document context during the debate itself.

Three CrewAI Agents are created. The Advocate agent uses claude-3-5-sonnet-20241022 and is instructed to build the strongest possible evidence-based case supporting a positive recommendation. It is meant to be persuasive and data-driven. The Critic agent uses gpt-4o and is instructed to challenge every assumption, identify weaknesses, quantify risks, and steelman the opposing view. Using a different AI provider for the Critic is intentional — different models have different strengths and blind spots, so a GPT-4o Critic will often catch things Claude Sonnet missed. The Judge agent uses gemini/gemini-1.5-pro and has all three tools available. It is instructed to read both the Advocate and Critic outputs, search for additional evidence, do any needed calculations, and deliver a final recommendation with a balanced conclusion, confidence score, and action items.

Three CrewAI Tasks are defined. The Advocate task asks the Advocate agent to build the case. The Critic task asks the Critic agent to challenge it (with context from the Advocate task). The Judge task asks the Judge agent to synthesise both (with context from both previous tasks). The Process.sequential setting means tasks execute one after another — Advocate runs first, then Critic reads Advocate's output, then Judge reads both.

run_debate() constructs the context text from retrieved document chunks, creates all agents and tasks, creates the Crew, and calls crew.kickoff(). The output is accessed via crew_output.tasks_output which is a list of task result objects. Token counts are estimated from output text length (4 characters per token) because CrewAI does not expose exact token counts. Cost is calculated from these estimates. A DebateResult object is constructed and returned along with a list of CostRecord objects.

---

### BACKEND/API

**backend/api/pipeline.py**

This is the orchestrator — the function that calls everything else in the right order. process_query() is the single function that runs when a user submits a query. Everything from PII detection to the final database write goes through here.

Step by step:

A trace is created in Langfuse at the start. A unique query_id UUID is generated. Empty lists for costs and models_used are initialized.

Step 12 memory prep happens before step 1 in the code — user memories are fetched from PostgreSQL before the pipeline begins, so they are available for the RAG generation step. Memory extraction from the current query also happens here (if the user mentions their role in this query, it gets stored before the answer is generated).

Step 1: scan_and_redact() from pii_detector is called. The redacted version of the query (safe_query) is used for all AI calls from this point. The original query is stored in the database but AI models only ever see the redacted version.

Step 2: classify_query() from llm_router calls Groq with function calling. Returns a ClassificationResult and a CostRecord. If classification fails for any reason (API down, malformed response), a fallback classification is constructed — medium complexity, low risk, no debate required. The pipeline always continues.

Step 3: If force_fresh is not set, cache_lookup() from vector_store is called. If a cache hit is found with sufficient certainty, a QueryResponse is immediately returned — no AI model is called, cost is zero, latency is under 100ms. The cache response includes all the same fields as a normal response so the frontend displays it identically.

Step 4: check_guardrails() is called. If triggered rules exist, or if the classifier set requires_governance_review, or if PII was detected, needs_governance is True. A QueryLog row is inserted first (so the foreign key constraint on GovernanceRecord is satisfied), then a GovernanceRecord row is inserted with status "pending". The GOVERNANCE_PENDING Prometheus gauge is incremented. A QueryResponse is returned immediately with governance_required=True and a human-readable message telling the user their query is under review. The pipeline stops here for flagged queries.

Step 5: rewrite_query() from llm_router is called. The rewritten version is used for step 6.

Step 6: hybrid_search() from vector_store is called with the rewritten query. Returns up to 10 chunks.

Step 7: rerank_chunks() from reranker is called. Returns top 5 chunks sorted by true relevance.

Step 8: build_routing_decision() from llm_router maps the classification to primary and fallback models.

Step 9: generate_rag_answer() from llm_router is called. It tries the primary model first. If it fails, it tries each fallback in order. The user's stored memories are passed as user_memories and injected into the system prompt. The cost and model name are recorded.

Step 10: If debate_triggered is True (complex classification, or force_debate flag, or high risk level), run_debate() from debate_crew is called. The three-agent debate runs. The Judge's output becomes the new initial_answer. All debate costs are appended to the costs list.

Step 11: calculate_confidence_score() from llm_router computes the grounding score and hallucination risk label.

Source citations are built from the chunk properties.

Step 13: Everything is written to PostgreSQL — a QueryLog row with all fields, and optionally a DebateRecord row if debate ran. db.flush() persists the rows within the current transaction. The transaction is committed by the get_db() dependency after the function returns.

The result is also stored in the Weaviate semantic cache for future queries.

Step 14: Prometheus metrics are recorded — request count, latency, LLM call counts, token counts, and costs.

Step 15: The complete QueryResponse is returned.

**backend/api/routes.py**

All HTTP endpoint definitions. Seven router objects, each with a prefix and tag.

query_router handles POST /query (calls process_query), GET /query/history (returns last 50 queries for a user), GET /query/{query_id} (returns full detail of one query including model cost breakdown).

document_router handles POST /documents/upload (receives multipart form data with the file and user_id, calls ingest_document, creates a DocumentRecord), POST /documents/upload-url (calls ingest_url), GET /documents/list (returns all DocumentRecord rows for a user), DELETE /documents/{document_id} (deletes from both Weaviate and PostgreSQL).

governance_router handles GET /governance/pending (joins GovernanceRecord with QueryLog to return all pending items with query preview), POST /governance/action (updates the GovernanceRecord with reviewer decision, decrements GOVERNANCE_PENDING gauge), GET /governance/audit (returns approved and rejected records ordered by review time).

finops_router handles GET /finops/summary with a days parameter. It queries all QueryLog rows from the last N days and calculates: total cost (sum of estimated_cost_inr), total queries (count), cache hit rate (cache_hits / total), cost saved by cache (cache_hits * average_cost), cost by model (aggregated from model_cost_breakdown JSON columns), cost by day (grouped by created_at date), and top 10 most expensive queries.

memory_router handles GET /memory/{user_id} (calls get_user_memories and returns UserMemoryResponse), DELETE /memory/{user_id} (deletes all UserMemory rows for the user).

eval_router handles POST /eval/run (calls run_trulens_evaluation with optional custom queries, saves the EvaluationRun to PostgreSQL), GET /eval/history (returns last 20 EvaluationRun rows).

feedback_router handles POST /feedback (creates a FeedbackRecord with query_id, user_id, rating, and optional comment).

---

### BACKEND/EVALUATION

**backend/evaluation/trulens_eval.py**

RAG quality measurement. DEFAULT_EVAL_QUERIES is a list of 10 general enterprise questions used when no custom queries are provided.

run_trulens_evaluation() first tries to import TruLens. If TruLens is not installed or not configured, it calls _mock_evaluation() which returns plausible random scores between 0.5 and 0.95 seeded with random.seed(42) for reproducibility. This mock behavior means the evaluation page works even without TruLens configured — you see scores, just not real ones.

When TruLens is available, a TruOpenAI provider is created (backed by GPT-4o-mini). Three feedback functions are defined: relevance (does the answer address the question), context_relevance (does the retrieved context actually help answer the question), and groundedness_measure_with_cot_reasons (is every claim in the answer traceable to the context, using chain-of-thought reasoning). For each query in the list, the function runs rewrite_query, hybrid_search, rerank_chunks, and generate_rag_answer using haiku for speed and cost, then calls each feedback function on the query, answer, and context. The scores are aggregated into averages. Results are returned as an EvaluationRunResponse.

---

### BACKEND/MAIN.PY

The FastAPI application entry point. The lifespan context manager runs at startup: create_all_tables() creates any missing database tables, ensure_collections() creates any missing Weaviate collections. At shutdown: flush_langfuse() sends any buffered traces, close_client() closes the Weaviate connection cleanly.

CORS middleware is added with allow_origins=["*"] — this is appropriate for development and should be tightened to specific domains in production.

A timing middleware adds an X-Process-Time header to every response so you can see exactly how long each request took.

The seven routers are registered. Three special endpoints are defined without a router: GET /health returns the environment and version, GET /metrics returns Prometheus metrics, GET / returns a simple JSON response with links.

---

### FRONTEND/API_CLIENT.PY

A minimal HTTP client wrapper. _base() reads the backend URL from Streamlit's session_state (which is set by the sidebar input in app.py). post(), get(), and delete() call httpx with a 120-second timeout (debate takes time), raise on HTTP errors, return the JSON response, and show a Streamlit error message if anything fails. Returning None on failure means all frontend pages must check if the response is None before using it.

---

### FRONTEND/APP.PY

The Streamlit application shell. st.set_page_config() must be the first Streamlit call in the file. Custom CSS is injected via st.markdown with unsafe_allow_html=True — this defines styles for main-header, sub-header, metric-card, risk color classes (risk-low, risk-medium, risk-high), badge styles for each complexity level, and rounded button corners.

The sidebar contains the navigation radio (8 pages), user_id input (defaults to "user_001"), session_id (generated once per browser session as a UUID), and backend_url input (defaults to http://localhost:8000). These values are stored in st.session_state and read by all pages.

The if/elif chain at the bottom imports the correct page module and calls its render() function. Imports are inside the if/elif blocks rather than at the top of the file — this is intentional in Streamlit because every page navigation triggers a full Python re-run, and importing all pages on every run wastes time.

---

### FRONTEND/PAGES

**query_page.py**

The main page of the application. A text area for the query (up to 4000 characters), checkboxes for force_debate and force_fresh, and a Submit button. A Recent Query History expander shows the last 10 queries with complexity, cost, and cache status.

When submitted, st.status() shows a fake progress display with descriptive messages ("Scanning for PII...", "Classifying query...", etc.) while the actual HTTP request runs in the background. The complete payload (query, session_id, user_id, force_debate, force_fresh) is POSTed to /query.

The response is displayed in this order: governance hold message if flagged, then classification badges (complexity, risk, cache status, debate status, latency), then a confidence progress bar with hallucination risk label, then the answer text, then source citations in an expander, then the debate transcript in three separate expanders (one per agent), then cost breakdown in a DataFrame, then thumbs up/down feedback buttons.

The debate transcript display accesses result["debate_result"]["advocate"]["output"], result["debate_result"]["critic"]["output"], and result["debate_result"]["judge"]["output"] — this matches exactly the structure defined in schemas.py DebateResult and AgentOutput.

**document_page.py**

Three tabs. Upload File tab uses Streamlit's file_uploader widget (accepts the supported extensions up to 50MB) and sends the file as multipart form data directly to the backend using httpx. This is done with raw httpx rather than the api_client wrapper because multipart form uploads require special handling. Upload URL tab sends a POST request with the URL as a query parameter. My Documents tab calls GET /documents/list and shows each document with filename, type, chunk count, status, and a delete button. The delete button calls DELETE /documents/{document_id} and then calls st.rerun() to refresh the list.

**governance_page.py**

Shows the human review queue. Calls GET /governance/pending and displays each item with its risk level, PII detection status, query preview, triggered rule, PII types, and risk summary. For each item there is a text input for a reviewer note and Approve/Reject buttons. Clicking Approve POSTs to /governance/action with action="approved". Clicking Reject POSTs with action="rejected". After either action, st.rerun() refreshes the page so the processed item disappears from the queue.

**audit_page.py**

Shows completed governance decisions (approved and rejected). Calls GET /governance/audit. Provides a filter by action (All/approved/rejected). Displays summary metrics (total decisions, approved count, rejected count, approval rate). Shows a filterable DataFrame with all decisions. Provides a CSV export button using st.download_button(). Shows the top 20 decisions in expandable detail view.

**finops_page.py**

The cost dashboard. Calls GET /finops/summary?days={days} where days is selected from a dropdown (7/14/30/90). Displays five top-level KPI metrics. Uses Plotly to render: a bar chart of cost by model, a line chart of daily cost trend, a pie chart of cost distribution, a gauge showing cache hit rate (Plotly indicator gauge with color zones — red 0-30%, yellow 30-60%, green 60-100%), and a table of the most expensive queries. If the backend is unavailable, _show_demo_data() shows fake charts so the page is not just an error message.

**evaluation_page.py**

Two tabs. Run Evaluation tab optionally accepts custom queries (one per line) and POSTs to /eval/run. The result is displayed immediately using _display_eval_results() which shows three Plotly gauge charts for the three metrics (same color zone scheme as the cache gauge) and a per-query DataFrame with color-coded scores. It also shows the three worst-performing queries by groundedness score so you know which queries to focus on improving. Evaluation History tab calls GET /eval/history and shows a DataFrame of past runs, plus a Plotly line chart showing how the three metrics have changed across evaluation runs — this is how you track whether prompt changes or document additions improved quality.

**memory_page.py**

Shows stored memories for a user. Calls GET /memory/{user_id}. If memories exist, shows them in a table with memory_key (formatted nicely), memory_value, and confidence. If no memories, shows an instructional message with an example of how to create them ("I am the CFO..."). A clear button with a confirmation checkbox calls DELETE /memory/{user_id}. An expandable "How it works" section explains the pattern matching mechanism and how memories are injected into the system prompt.

**health_page.py**

Shows system status. Makes a direct httpx call to /health to check if the backend is running. Shows Weaviate and Neon as informational links (they require their own consoles). Shows links to Langfuse Cloud, Grafana Cloud, Weaviate Cloud, and Neon consoles. A "Fetch Live Metrics" button makes a direct httpx call to /metrics and shows only the enterprise_ai_* metric lines (filters out the prometheus internal metrics). Shows current configuration values (backend URL, user ID, session ID, environment, version).

---

### TESTS/PROMPTFOO/PROMPTFOO.YAML

Seven test cases for the classification and rewriting prompts. Each test defines a query variable and assertion conditions. The assertions use Promptfoo's built-in contains-json type (verifies the response is valid JSON) and the javascript type (custom JavaScript code that parses the JSON and checks specific fields). For example the acquisition test asserts that complexity is "complex", risk_level is "high", and debate_required is true. The rewriting test asserts that the rewritten query does not contain "last time" (a vague temporal reference that should be made specific) and is not empty. Run with promptfoo eval from the tests/promptfoo directory after npm install -g promptfoo.

---

### DOCS/GRAFANA_DASHBOARD.JSON

A pre-built Grafana dashboard that can be imported with one click. Contains eight panels:

Total Queries: a Prometheus stat panel showing enterprise_ai_requests_total.
Total Cost (INR): a stat panel showing enterprise_ai_cost_inr_total.
Cache Hit Rate: a stat panel derived from enterprise_ai_cache_hits_total / enterprise_ai_requests_total.
Pending Governance: a stat panel showing enterprise_ai_governance_pending (the gauge metric).
Request Rate by Complexity: a time-series panel showing rate(enterprise_ai_requests_total[5m]) broken down by complexity label.
P95 Latency by Complexity: a time-series panel showing histogram_quantile(0.95, ...) broken down by complexity label.
LLM Calls by Model: a time-series panel showing rate(enterprise_ai_llm_calls_total[5m]) broken down by model label.
Errors by Stage: a time-series panel showing rate(enterprise_ai_errors_total[5m]) broken down by stage label.

---

### SCRIPTS

**scripts/setup.sh**

One-time setup script. Checks Python version. Creates a venv/ virtual environment if it does not exist. Activates it. Upgrades pip. Runs pip install -r requirements.txt. Downloads the spaCy en_core_web_sm model. Copies .env.example to .env if .env does not exist. Creates the uploads/ directory. Attempts to run alembic upgrade head if DATABASE_URL looks like it has been configured.

**scripts/dev.sh**

Development runner. Activates the venv. Kills anything running on ports 8000 and 8501 (to avoid "port already in use" errors). Starts uvicorn in the background, waits up to 30 seconds for it to respond to /health, then starts streamlit. Traps the exit signal so both processes are killed when you press Ctrl+C.

**scripts/download_spacy.sh**

One-liner that runs python -m spacy download en_core_web_sm with an echo before and after.

---

### .STREAMLIT/CONFIG.TOML

Streamlit theme configuration. Sets primary color to #4f46e5 (indigo), background to white, secondary background to light gray (#f8f9fa), text to near-black (#1a1a2e), and font to sans serif. Sets maxUploadSize to 50MB (the default is 200MB, but 50MB is reasonable for enterprise documents). Disables CORS for the Streamlit server and enables XSRF protection. Disables usage stats gathering.

---

### .STREAMLIT/SECRETS.TOML.EXAMPLE

Template for Streamlit Cloud secrets. Streamlit Cloud uses this file format instead of .env. The only secret needed here is BACKEND_URL pointing to the deployed Render API URL. All other secrets are backend-only and set in the Render dashboard.

---

## PART 4 — THE COMPLETE QUERY PIPELINE WITH EXAMPLES

Let us trace what happens for three different real-world queries.

### Example 1: Simple Query (Cache Miss Then Cache Hit)

A user types "What is our current headcount?" and clicks Submit.

The Streamlit frontend POSTs to /query with the payload. The backend starts process_query().

Langfuse trace is created. User memories are fetched from PostgreSQL — this user has stored role="hr_manager" from a previous session.

Step 1 PII scan: "What is our current headcount?" — no PII detected. safe_query is unchanged.

Step 2 Classification: Groq's Llama3-70b is called with the function calling schema. It returns complexity="simple", complexity_score=0.1, risk_level="low", risk_categories=[], domain="hr", debate_required=False, requires_governance_review=False. Cost: approximately 0.01 INR for a small prompt and short output.

Step 3 Cache check: Weaviate's SemanticCache is searched. Suppose this is the first time this query has been asked. No cache entry exists. Pipeline continues.

Step 4 Guardrails: No financial advice patterns, no legal patterns, no sensitive financial patterns match. is_safe is True. No governance pause.

Step 5 Rewriting: Groq rewrites "What is our current headcount?" to "total employee count current workforce size headcount". This adds keywords that will improve BM25 retrieval.

Step 6 Hybrid search: Weaviate searches DocumentChunk collection. The user has uploaded an HR report. Weaviate finds ten chunks — some from the "Executive Summary" section mentioning total headcount, some from the "Headcount by Department" section. Each chunk gets a hybrid score combining vector similarity and BM25 keyword match.

Step 7 Reranking: Cohere ranks the ten chunks. The chunk containing "Total headcount as of December 2024: 2,847 employees across 8 locations" gets the highest rerank score. The top 5 chunks are returned.

Step 8 Routing: Complexity is simple, so primary_model is "claude-3-haiku-20240307" with fallback to "gpt-4o-mini".

Step 9 RAG answer: Haiku is called with the system prompt, the 5 context chunks, and the user memory (memory says role is hr_manager, so the system prompt includes "User context — role: hr_manager"). Haiku generates an answer citing specific chunks: "According to the HR Report Q4 2024 (Headcount Summary section), our current total headcount is 2,847 employees distributed across 8 locations..."

Step 10 No debate: complexity is simple, force_debate is False, risk is low. Debate is skipped.

Step 11 Confidence score: The answer mentions numbers and phrases that appear in the context chunks. High word overlap gives a confidence of 0.85, hallucination risk is "low".

Step 13 Database: QueryLog row is inserted with all fields. estimated_cost_inr might be around 0.02 INR total (classification + RAG).

Cache store: The query and answer are inserted into SemanticCache.

Step 14 Prometheus: REQUEST_COUNT incremented for complexity=simple, risk_level=low, cache_hit=False. REQUEST_LATENCY observed.

Response is returned. The frontend shows the answer with a green confidence bar, green hallucination risk indicator, source citations from the HR report, and cost breakdown showing Groq classification cost and Haiku RAG cost.

The next day another employee asks "How many people work here?" The cache_lookup is called. Weaviate vectorises "How many people work here?" and finds the cached entry for "What is our current headcount?" with a certainty of 0.94 (above the 0.92 threshold). A cache hit is returned instantly. No AI is called. Cost is zero. The frontend displays the same answer with "Cache: HIT" badge.

---

### Example 2: High-Risk Query with PII (Governance Pause)

An employee types "I need advice on whether I should invest my savings of ₹50 lakh in our company stock. My Aadhaar is 1234 5678 9012."

Step 1 PII scan: AADHAAR_PATTERN detects "1234 5678 9012". It is redacted to AADHAAR_NUMBER. The safe_query becomes "I need advice on whether I should invest my savings of ₹50 lakh in our company stock. My Aadhaar is AADHAAR_NUMBER". has_pii is True, pii_types is ["AADHAAR"].

Step 2 Classification: Groq classifies this as complexity="medium", risk_level="high", risk_categories=["financial", "pii"], requires_governance_review=True.

Step 3 Cache check: Not a cached query.

Step 4 Guardrails: check_guardrails() finds "should i invest" matches the pattern r"\bshould i (?:buy|sell|invest)\b". triggered_rules is ["financial_advice_request"]. needs_governance is True because: is_safe is False (guardrail triggered), requires_governance_review is True (classifier said so), pii_result.has_pii is True (Aadhaar found). All three are True.

A QueryLog row is inserted. A GovernanceRecord row is inserted with status="pending", triggered_rule="financial_advice_request", pii_detected=True, pii_types=["AADHAAR"], risk_summary="Risk: high | Rules: ['financial_advice_request']". GOVERNANCE_PENDING Prometheus gauge incremented.

The response returned to the user: "Your query requires compliance review before processing. A governance reviewer has been notified. Track status using ID: [governance_id]".

The frontend shows a yellow warning box with the governance ID. The user waits.

A compliance reviewer opens the Governance Queue page. They see this query (with the Aadhaar redacted in the preview), the risk level (HIGH), PII detected (YES — AADHAAR), and the triggered rule (financial_advice_request). They type a note "Financial advice query with PII — rejected per policy" and click Reject. The /governance/action endpoint updates the GovernanceRecord status to "rejected", records the reviewer ID and note, sets reviewed_at timestamp, decrements GOVERNANCE_PENDING gauge.

The query is never processed by any AI. The audit log permanently records this decision.

---

### Example 3: Complex Strategic Query with Debate

A CFO types "Should we acquire TechStartup XYZ for ₹200 crore given their ₹40 crore ARR and 60% growth rate?"

Step 1 PII scan: No PII detected. safe_query unchanged.

Step 2 Classification: Groq returns complexity="complex", complexity_score=0.92, risk_level="high", risk_categories=["financial", "strategic", "legal"], debate_required=True, requires_governance_review=True.

Step 4 Guardrails: SENSITIVE_FINANCIAL_PATTERNS checks for acquisition mentions — "acquisition" combined with a monetary amount matches. triggered_rules is ["sensitive_financial_data"]. needs_governance is True.

Governance record created. Query paused.

In a company that has configured GOVERNANCE_AUTO_APPROVE=true for the CFO role, or where the CFO is also the reviewer, the query is approved. (In this example let us say the CFO is also the admin reviewer and approves it.)

After approval, the CFO resubmits the query or clicks a "Retry" button that resubmits with force_fresh=True (to bypass the governance check with a fresh submission). Now needs_governance is False (the governance system relies on the classifier — if the CFO resubmits and the system recognizes it differently, or if the governance record was already created and the retry path skips step 4, the query continues).

Step 5 Rewriting: Groq rewrites to "acquisition valuation analysis ARR growth rate ₹200 crore fintech startup due diligence criteria".

Step 6 Hybrid search: Weaviate retrieves chunks from uploaded M&A framework documents, due diligence checklists, industry benchmarks, and the startup's uploaded financial model.

Step 7 Reranking: Cohere ranks chunks. The most relevant are from the M&A valuation framework ("typical SaaS acquisition multiples range from 8-15x ARR for high-growth companies") and due diligence checklist.

Step 8 Routing: Complex query, primary_model is "claude-3-opus-20240229".

Step 9 Initial RAG answer from Opus: A structured analysis citing the documents.

Step 10 Debate triggered: debate_required is True and risk is high. run_debate() is called.

Advocate (Claude Sonnet) builds the case: "The acquisition price of ₹200 crore represents a 5x ARR multiple for a company growing at 60%. Based on the M&A Framework document, this falls below the industry median of 8x ARR for high-growth SaaS companies, suggesting the price is attractive. The 60% growth rate (cited in Section 3.2 of the Financial Model) indicates strong product-market fit..."

Critic (GPT-4o) challenges: "The 5x ARR multiple may appear attractive but the M&A Due Diligence Checklist (Section 7) flags customer concentration risk — if the top 3 customers represent more than 40% of ARR, the effective risk-adjusted multiple is higher. The 60% growth rate requires verification: is this month-over-month or year-over-year? The Financial Model document shows Q4 growth was 35%..."

Judge (Gemini Pro) synthesises and uses tools: Calls CalculatorTool with "200 / 40" to verify the 5x multiple. Calls CurrentDateTool to note the evaluation date. Calls DocumentSearchTool with "customer concentration ARR breakdown" to find additional context. Produces: "Final Recommendation: CONDITIONAL PROCEED. The acquisition valuation is defensible at 5x ARR given 60% growth, corroborated by industry benchmark data. However, three conditions must be verified: (1) Customer concentration below 30% (per Due Diligence Checklist section 7.3), (2) YoY rather than MoM growth rate, (3) Technology stack compatibility assessment. Confidence: 72%. Priority action items: [1] Request customer breakdown, [2] Conduct technical due diligence, [3] Negotiate earnout clause."

The Judge's output becomes the final_answer.

Step 11 Confidence score: The answer references specific numbers and sections from documents. Score is 0.72, hallucination risk is "medium".

Step 13 Database: QueryLog and DebateRecord rows are written. Total cost for this query might be 8-15 INR (Groq classification + Groq rewrite + Cohere rerank + Opus RAG + Sonnet advocate + GPT-4o critic + Gemini judge).

The frontend shows the full debate transcript with three expandable sections, the Judge's final recommendation as the main answer, a 72% confidence bar with yellow "MEDIUM" hallucination risk, source citations, and the itemized cost breakdown showing each model's contribution.

---

## PART 5 — HOW ALL SERVICES CONNECT TO EACH OTHER

The FastAPI backend is the central hub. Every other service is called by the backend, not directly by the frontend.

The frontend only talks to the backend via HTTP. The frontend has no database connection, no Weaviate connection, no direct AI API keys. It only needs the BACKEND_URL.

The backend talks to PostgreSQL (Neon) for all persistent structured data. The async engine manages a connection pool. Every route function gets a session via Depends(get_db).

The backend talks to Weaviate Cloud for document chunk storage and semantic search. The singleton client is created once at startup and reused.

The backend talks to Groq, Anthropic, OpenAI, and Google via LiteLLM. LiteLLM is a library — it makes HTTP calls to each provider's API under the hood using the provider's own SDK.

The backend talks to Cohere directly (not via LiteLLM) for reranking because LiteLLM does not abstract the reranking API.

The backend talks to Langfuse Cloud for tracing. Every trace and generation span is sent to Langfuse's API asynchronously in a background thread, so it does not add latency to the user's request.

Prometheus scrapes the /metrics endpoint on the backend. Grafana Cloud queries Prometheus. The user sees the Grafana dashboard in a browser — this is completely separate from the Streamlit frontend.

---

## PART 6 — WHAT HAPPENS IF EACH SERVICE IS DOWN

Weaviate down: hybrid_search() raises an exception caught in pipeline.py. raw_chunks becomes []. rerank_chunks() returns []. generate_rag_answer() is called with no context. The AI answers from its training data only (not from documents). Confidence score is very low (no context means no grounding). The answer is still returned — degraded but not broken. An error is recorded in Prometheus ERROR_COUNT for stage "rag_generation".

PostgreSQL down: QueryLog cannot be written. The pipeline catches the exception and logs it. The response is still returned to the user — they get their answer but it is not stored. This is acceptable data loss compared to failing the entire request.

Langfuse down: The NoOpTrace class handles this. All trace calls are no-ops. No exceptions reach the pipeline.

Groq down: classify_query() fails. The retry decorator tries 3 times. If all fail, the fallback ClassificationResult is used (medium complexity, low risk). The pipeline continues with slightly less-optimal routing.

Primary LLM (Claude Opus) down for complex query: generate_rag_answer() tries each model in the fallback chain (gpt-4o, gemini-1.5-pro) until one succeeds. The model that actually answered is recorded in the QueryLog.

Cohere down: rerank_chunks() catches the exception and returns chunks sorted by original Weaviate vector score. Answers are slightly less accurate but the system continues.

---

## PART 7 — COMMON INTERVIEW QUESTIONS AND HOW TO ANSWER THEM

Why use LiteLLM instead of calling Anthropic's SDK directly?
Because enterprises need vendor flexibility. If Claude's prices double or their API goes down, you switch one string ("claude-3-opus-20240229" to "gpt-4o") and nothing else in the codebase changes. LiteLLM normalises the request and response format across all providers.

Why Groq for classification but Claude for RAG?
Groq has extremely fast inference (tokens-per-second is 10x faster than most providers) because they use custom LPU chips. For classification we need a result in under a second because it runs on every single query. For RAG generation, quality matters more than raw speed, so Claude's superior reasoning is worth the extra latency.

Why hybrid search instead of pure vector search?
Pure vector search is great for semantic similarity ("what are the revenue projections" finds chunks about financial forecasts even if those exact words are not used) but misses specific terms ("what is the EBITDA for FY24" might not vector-match well if "EBITDA" is not common in the training data). BM25 keyword search is great for specific terms but misses semantic similarity. Hybrid combines both and is strictly better than either alone for enterprise documents which contain both specific terminology and general language.

Why do you store costs in INR instead of USD?
Because the users are in India and thinking about costs in rupees. Psychological accessibility of the cost data matters for FinOps adoption. If people see "₹0.12 per query" rather than "$0.001", they make better decisions about AI governance.

How does the semantic cache work?
When a query is answered, both the query and answer are stored in Weaviate's SemanticCache collection with a vector embedding of the query. When a new query comes in, Weaviate does a vector similarity search on the cache. If a cached entry has a certainty score above 0.92, it means the new query is semantically identical to the cached query — they are asking the same thing in different words. The cached answer is returned without calling any AI. This is different from a traditional key-value cache which only matches exact strings.

What is the RAG Triad and why does it matter?
Answer Relevance measures whether the answer addresses the question — a high score means the AI did not go off-topic. Context Relevance measures whether the retrieved chunks actually help answer the question — a low score means the document search is returning irrelevant chunks, which is a retrieval problem. Groundedness measures whether the answer is supported by the retrieved context — a low score means the AI is hallucinating, making up things not in the documents. All three scores together tell you where your RAG pipeline is weak: retrieval, generation, or both.

Why is the migration important and what did you have to fix in it?
The migration must exactly mirror the ORM model column names and types. If the migration creates a column named "reviewer_notes" but the ORM accesses "reviewer_note", every governance action write would fail with a column-not-found error. Similarly "results_detail" vs "results_json" and "user_memory" vs "user_memories" (table name). These mismatches are a classic real-world problem where the ORM is updated but the migration is not kept in sync.

---

## PART 8 — THE TECHNOLOGY DECISIONS EXPLAINED

FastAPI over Flask: FastAPI is async-native which means it can handle hundreds of concurrent requests efficiently because I/O operations (database queries, API calls) do not block other requests. Flask is synchronous by default. For an AI application where every request makes multiple external API calls, async is essential.

Weaviate over Pinecone or Chroma: Weaviate is used for two purposes in this project — document RAG and semantic cache. Using one service for both avoids adding another infrastructure dependency. Weaviate's hybrid search (vector + BM25) is a first-class feature. The free cloud tier supports production-level sandboxes.

CrewAI over LangChain agents: CrewAI has a cleaner abstraction for role-based multi-agent systems. Each agent has a clear role (Advocate, Critic, Judge), goal, and backstory that shapes its behavior. The sequential process ensures agents read each other's work. LangChain's agent framework is more general but more complex for this specific use case.

Presidio over regex-only PII detection: Regex can catch structured PII (Aadhaar, PAN, phone numbers with known formats) but cannot reliably detect names, locations, or unstructured PII. Presidio uses a named entity recognition model (spaCy) to detect entities in context — "Call John Smith" detects John Smith as a PERSON even though it has no fixed format.

PostgreSQL over MongoDB for structured data: Query logs and governance records are highly structured and relational — GovernanceRecord references QueryLog, DebateRecord references QueryLog, FeedbackRecord references QueryLog. SQL foreign keys and joins are the right tool. MongoDB's flexibility is unnecessary when you know exactly what your schema looks like.

Alembic for migrations: Without migration tracking, database schema and application code can get out of sync. Alembic records every schema change in version files and tracks which version the database is currently at. When you deploy a new version, alembic upgrade head runs only the migrations that have not been applied yet.

Pydantic for validation: Every data boundary in the system — API input, API output, LLM output, database read — goes through a Pydantic model. If the LLM returns a field that should be a float but is a string, Pydantic raises a validation error immediately rather than letting a string propagate through the system until it causes a mysterious error somewhere else.

---

This is the complete picture of every file, every function, every design decision, and every data flow in the Enterprise AI Decision Intelligence Platform.
