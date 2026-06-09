"""
backend/core/config.py
──────────────────────
Centralised application settings loaded from environment variables / .env file.
All other modules import from here — never read os.environ directly.
"""

from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ── LLM Keys ──────────────────────────────────────────────────────────────
    anthropic_api_key: str = ""
    openai_api_key: str = ""
    google_api_key: str = ""
    groq_api_key: str = ""
    cohere_api_key: str = ""

    # ── Database ──────────────────────────────────────────────────────────────
    database_url: str = ""
    database_url_sync: str = ""

    # ── Weaviate ──────────────────────────────────────────────────────────────
    weaviate_url: str = ""
    weaviate_api_key: str = ""

    # ── Langfuse ──────────────────────────────────────────────────────────────
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    langfuse_host: str = "https://cloud.langfuse.com"

    # ── Grafana ───────────────────────────────────────────────────────────────
    grafana_prometheus_url: str = ""
    grafana_user: str = ""
    grafana_api_key: str = ""

    # ── App ───────────────────────────────────────────────────────────────────
    app_env: str = "development"
    app_secret_key: str = "change-me"
    log_level: str = "INFO"

    # ── Cache ─────────────────────────────────────────────────────────────────
    cache_similarity_threshold: float = 0.92
    cache_enabled: bool = True

    # ── Routing ───────────────────────────────────────────────────────────────
    complexity_simple_max: float = 0.35
    complexity_medium_max: float = 0.70

    # ── Governance ────────────────────────────────────────────────────────────
    reviewer_emails: str = "reviewer@yourcompany.com"

    # ── Streamlit ─────────────────────────────────────────────────────────────
    backend_url: str = "http://localhost:8000"


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
