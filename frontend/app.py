"""
frontend/app.py
────────────────
Streamlit main entry point.
Run with: streamlit run frontend/app.py
"""

import streamlit as st

st.set_page_config(
    page_title="Enterprise AI Platform",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
    .main-header {
        font-size: 2rem;
        font-weight: 700;
        color: #1a1a2e;
        margin-bottom: 0.25rem;
    }
    .sub-header {
        color: #555;
        font-size: 0.95rem;
        margin-bottom: 1.5rem;
    }
    .metric-card {
        background: #f8f9fa;
        border-radius: 8px;
        padding: 1rem;
        border-left: 4px solid #4f46e5;
    }
    .risk-low { color: #16a34a; font-weight: bold; }
    .risk-medium { color: #d97706; font-weight: bold; }
    .risk-high { color: #dc2626; font-weight: bold; }
    .badge {
        display: inline-block;
        padding: 2px 8px;
        border-radius: 4px;
        font-size: 0.75rem;
        font-weight: 600;
    }
    .badge-simple { background: #dcfce7; color: #166534; }
    .badge-medium { background: #fef3c7; color: #92400e; }
    .badge-complex { background: #fee2e2; color: #991b1b; }
    .stButton>button {
        border-radius: 6px;
    }
</style>
""", unsafe_allow_html=True)

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## 🧠 Enterprise AI Platform")
    st.markdown("---")

    page = st.radio(
        "Navigation",
        [
            "🔍 Query Engine",
            "📄 Document Upload",
            "🛡️ Governance Queue",
            "📋 Audit Log",
            "💰 FinOps Dashboard",
            "🧪 Evaluation",
            "🧠 User Memory",
            "📊 System Health",
        ],
        label_visibility="collapsed",
    )

    st.markdown("---")
    st.markdown("**Settings**")

    if "user_id" not in st.session_state:
        st.session_state.user_id = "user_001"
    if "session_id" not in st.session_state:
        import uuid
        st.session_state.session_id = str(uuid.uuid4())[:8]

    st.session_state.user_id = st.text_input(
        "User ID", value=st.session_state.user_id, key="uid_input"
    )
    st.caption(f"Session: `{st.session_state.session_id}`")

    backend_url = st.text_input(
        "Backend URL",
        value="http://localhost:8000",
        key="backend_url",
    )
    st.session_state.backend_url = backend_url

    st.markdown("---")
    st.caption("Enterprise AI Platform v1.0")

# ── Route pages ───────────────────────────────────════════════════════════════
if page == "🔍 Query Engine":
    from frontend.pages import query_page
    query_page.render()

elif page == "📄 Document Upload":
    from frontend.pages import document_page
    document_page.render()

elif page == "🛡️ Governance Queue":
    from frontend.pages import governance_page
    governance_page.render()

elif page == "📋 Audit Log":
    from frontend.pages import audit_page
    audit_page.render()

elif page == "💰 FinOps Dashboard":
    from frontend.pages import finops_page
    finops_page.render()

elif page == "🧪 Evaluation":
    from frontend.pages import evaluation_page
    evaluation_page.render()

elif page == "🧠 User Memory":
    from frontend.pages import memory_page
    memory_page.render()

elif page == "📊 System Health":
    from frontend.pages import health_page
    health_page.render()
