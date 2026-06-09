"""
frontend/pages/health_page.py
──────────────────────────────
System health dashboard — backend status, Langfuse link, Grafana link.
"""

import streamlit as st
from frontend.api_client import get
import httpx


def render():
    st.markdown('<div class="main-header">📊 System Health</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="sub-header">Real-time system status, observability links, '
        'and infrastructure metrics.</div>',
        unsafe_allow_html=True,
    )

    backend_url = st.session_state.get("backend_url", "http://localhost:8000")

    # ── Backend Health ────────────────────────────────────────────────────────
    st.markdown("### 🔌 Service Status")

    col1, col2, col3, col4 = st.columns(4)

    # Backend
    with col1:
        try:
            r = httpx.get(f"{backend_url}/health", timeout=5)
            if r.status_code == 200:
                st.success("✅ **Backend API**  \nHealthy")
                health_data = r.json()
            else:
                st.error(f"⚠️ **Backend API**  \nStatus: {r.status_code}")
                health_data = {}
        except Exception as e:
            st.error(f"❌ **Backend API**  \nUnreachable: {str(e)[:30]}")
            health_data = {}

    # Langfuse
    with col2:
        try:
            r2 = httpx.get("https://cloud.langfuse.com", timeout=5)  # use your own account
            st.success("✅ **Langfuse Cloud**  \nReachable")
        except Exception:
            st.warning("⚠️ **Langfuse**  \nCheck API keys")

    # Weaviate
    with col3:
        st.info("🔍 **Weaviate**  \nSee Weaviate console")

    # Neon DB
    with col4:
        st.info("🐘 **Neon PostgreSQL**  \nSee Neon console")

    st.markdown("---")

    # ── Observability Links ───────────────────────────────────────────────────
    st.markdown("### 🔗 Observability Dashboards")
    link_col1, link_col2, link_col3, link_col4 = st.columns(4)

    link_col1.markdown(
        "[![Langfuse](https://img.shields.io/badge/Langfuse-LLM%20Tracing-blue)](https://cloud.langfuse.com)  \n"
        "**LLM Traces** — every AI call with tokens, cost, latency.  \n"
        "[Open Langfuse →](https://cloud.langfuse.com)"  # use your own account
    )

    link_col2.markdown(
        "**Grafana** — infrastructure metrics.  \n"
        "[Open Grafana →](https://grafana.com/auth/sign-in)"  # use your own account
    )

    link_col3.markdown(
        "**Weaviate Cloud** — vector DB console.  \n"
        "[Open Weaviate →](https://console.weaviate.cloud)"  # use your own account
    )

    link_col4.markdown(
        "**Neon Console** — PostgreSQL.  \n"
        "[Open Neon →](https://console.neon.tech)"  # use your own account
    )

    st.markdown("---")

    # ── Prometheus Metrics Raw ────────────────────────────────────────────────
    st.markdown("### 📈 Prometheus Metrics (raw)")
    if st.button("📥 Fetch Live Metrics"):
        try:
            r = httpx.get(f"{backend_url}/metrics", timeout=10)
            if r.status_code == 200:
                lines = [
                    l for l in r.text.split("\n")
                    if l.startswith("enterprise_ai") and not l.startswith("#")
                ]
                st.code("\n".join(lines[:40]) if lines else r.text[:1000], language="text")
            else:
                st.error(f"Could not fetch metrics: {r.status_code}")
        except Exception as e:
            st.error(f"Error fetching metrics: {e}")

    st.markdown("---")

    # ── Configuration summary ─────────────────────────────────────────────────
    st.markdown("### ⚙️ Current Configuration")
    st.markdown("*(Sensitive values are masked)*")

    config_items = {
        "Backend URL": backend_url,
        "User ID": st.session_state.get("user_id", "anonymous"),
        "Session ID": st.session_state.get("session_id", "N/A"),
        "Environment": health_data.get("env", "unknown"),
        "Version": health_data.get("version", "unknown"),
    }

    for k, v in config_items.items():
        st.markdown(f"- **{k}:** `{v}`")

    # ── API Docs ──────────────────────────────────────────────────────────────
    st.markdown("---")
    st.markdown(
        f"📖 **API Documentation** — "
        f"[Swagger UI]({backend_url}/docs) | [ReDoc]({backend_url}/redoc)"
    )
