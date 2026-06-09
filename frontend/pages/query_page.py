"""
frontend/pages/query_page.py
─────────────────────────────
Main query interface — streaming response, debate transcript,
source citations, confidence score, cost breakdown.
"""

import time
import streamlit as st
from frontend.api_client import get, post


def _risk_color(risk: str) -> str:
    return {"low": "🟢", "medium": "🟡", "high": "🔴"}.get(risk, "⚪")


def _complexity_badge(complexity: str) -> str:
    colors = {"simple": "#dcfce7", "medium": "#fef3c7", "complex": "#fee2e2"}
    text_colors = {"simple": "#166534", "medium": "#92400e", "complex": "#991b1b"}
    bg = colors.get(complexity, "#e5e7eb")
    tc = text_colors.get(complexity, "#374151")
    return (
        f'<span style="background:{bg};color:{tc};padding:2px 8px;'
        f'border-radius:4px;font-size:0.75rem;font-weight:600;">'
        f'{complexity.upper()}</span>'
    )


def render():
    st.markdown('<div class="main-header">🔍 Enterprise AI Query Engine</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="sub-header">Ask questions in plain English. '
        'Get grounded answers with source citations, confidence scores, and full cost tracking.</div>',
        unsafe_allow_html=True,
    )

    # ── Input area ────────────────────────────────────────────────────────────
    col1, col2 = st.columns([4, 1])
    with col1:
        query = st.text_area(
            "Your Question",
            placeholder=(
                "e.g. Should we acquire this fintech startup for ₹50 crore?\n"
                "What is our Q3 revenue growth strategy?\n"
                "What are the key HR policy changes?"
            ),
            height=100,
            key="query_input",
        )
    with col2:
        st.markdown("**Options**")
        force_debate = st.checkbox("Force Debate", help="Run 3-agent debate regardless of complexity")
        force_fresh = st.checkbox("Skip Cache", help="Bypass semantic cache")
        st.markdown("")
        submit = st.button("🚀 Submit Query", type="primary", use_container_width=True)

    # ── History quick access ──────────────────────────────────────────────────
    with st.expander("📜 Recent Query History"):
        history = get(f"/query/history?user_id={st.session_state.get('user_id','anonymous')}&limit=10")
        if history:
            for item in history:
                col_a, col_b, col_c, col_d = st.columns([3, 1, 1, 1])
                col_a.caption(item.get("query", "")[:80])
                col_b.caption(item.get("complexity", "").upper())
                col_c.caption(f"₹{item.get('cost_inr', 0):.3f}")
                col_d.caption("🎯 Cache" if item.get("cache_hit") else item.get("model", "")[-20:])
        else:
            st.caption("No history yet.")

    st.markdown("---")

    # ── Process query ─────────────────────────────────────────────────────────
    if submit and query.strip():
        with st.status("⚙️ Processing your query...", expanded=True) as status:
            st.write("🔒 Scanning for PII and sensitive content...")
            time.sleep(0.3)
            st.write("🤖 Classifying query complexity and risk...")
            time.sleep(0.2)
            st.write("🔍 Searching document knowledge base...")
            time.sleep(0.2)
            st.write("🧠 Generating grounded answer...")

            payload = {
                "query": query,
                "session_id": st.session_state.get("session_id", ""),
                "user_id": st.session_state.get("user_id", "anonymous"),
                "force_debate": force_debate,
                "force_fresh": force_fresh,
            }

            start = time.time()
            result = post("/query", json=payload)
            elapsed = time.time() - start

            if result:
                status.update(label="✅ Query complete!", state="complete", expanded=False)
            else:
                status.update(label="❌ Query failed", state="error")
                return

        if not result:
            return

        # ── Governance hold ───────────────────────────────────────────────────
        if result.get("governance_required"):
            st.warning("⏸️ **Query held for governance review**")
            st.info(result.get("final_answer", ""))
            st.code(f"Governance ID: {result.get('governance_id', 'N/A')}")
            return

        # ── Main result display ───────────────────────────────────────────────
        # Classification badges
        classification = result.get("classification", {}) or {}
        routing = result.get("routing", {}) or {}

        badge_col1, badge_col2, badge_col3, badge_col4, badge_col5 = st.columns(5)
        badge_col1.markdown(
            _complexity_badge(classification.get("complexity", "unknown")),
            unsafe_allow_html=True
        )
        risk = classification.get("risk_level", "unknown")
        badge_col2.markdown(f"**Risk:** {_risk_color(risk)} {risk.upper()}")
        badge_col3.markdown(f"**Cache:** {'✅ HIT' if result.get('cache_hit') else '❌ MISS'}")
        badge_col4.markdown(f"**Debate:** {'🎭 YES' if result.get('debate_triggered') else '—'}")
        badge_col5.markdown(f"**⏱️** {result.get('latency_ms', 0)}ms")

        st.markdown("")

        # Main answer
        confidence = result.get("confidence_score", 0)
        hal_risk = result.get("hallucination_risk", "medium")
        hal_icon = {"low": "🟢", "medium": "🟡", "high": "🔴"}.get(hal_risk, "⚪")

        st.markdown("### 💡 Answer")

        # Confidence meter
        conf_col1, conf_col2 = st.columns([3, 1])
        with conf_col1:
            st.progress(confidence, text=f"Grounding confidence: {confidence*100:.0f}%")
        with conf_col2:
            st.markdown(f"{hal_icon} Hallucination risk: **{hal_risk.upper()}**")

        st.markdown(result.get("final_answer", "No answer generated."))

        # ── Source Citations ──────────────────────────────────────────────────
        sources = result.get("sources", [])
        if sources:
            with st.expander(f"📎 Source Citations ({len(sources)} sources)"):
                for i, src in enumerate(sources, 1):
                    st.markdown(
                        f"**{i}. {src.get('document_name', 'Unknown')}** "
                        f"— *{src.get('section', '')}*  \n"
                        f"Relevance: `{src.get('relevance_score', 0):.3f}` | "
                        f"Excerpt: _{src.get('excerpt', '')[:200]}_"
                    )
                    st.markdown("---")

        # ── Debate Transcript ─────────────────────────────────────────────────
        debate = result.get("debate_result")
        if debate:
            st.markdown("### 🎭 Three-Agent Debate Transcript")

            with st.expander("✅ Advocate (Claude Sonnet) — The Case For"):
                st.markdown(f"*Model: `{debate['advocate']['model_used']}`*")
                st.markdown(debate["advocate"]["output"])
                st.caption(f"Cost: ₹{debate['advocate']['cost_inr']:.4f}")

            with st.expander("⚠️ Critic (GPT-4o) — The Case Against"):
                st.markdown(f"*Model: `{debate['critic']['model_used']}`*")
                st.markdown(debate["critic"]["output"])
                st.caption(f"Cost: ₹{debate['critic']['cost_inr']:.4f}")

            with st.expander("⚖️ Judge (Gemini Pro) — Final Synthesis"):
                st.markdown(f"*Model: `{debate['judge']['model_used']}`*")
                tools = debate["judge"].get("tools_called", [])
                if tools:
                    st.caption(f"🔧 Tools used: {', '.join(tools)}")
                st.markdown(debate["judge"]["output"])
                st.caption(f"Cost: ₹{debate['judge']['cost_inr']:.4f}")

        # ── Cost Breakdown ────────────────────────────────────────────────────
        with st.expander(f"💰 Cost Breakdown — Total: ₹{result.get('total_cost_inr', 0):.4f}"):
            cost_breakdown = result.get("cost_breakdown", [])
            if cost_breakdown:
                import pandas as pd
                df = pd.DataFrame(cost_breakdown)
                cols_to_show = [c for c in ["stage", "model", "total_tokens", "cost_inr"] if c in df.columns]
                st.dataframe(df[cols_to_show], use_container_width=True)

            models = result.get("models_used", [])
            if models:
                st.caption(f"Models used: {', '.join(models)}")

        # ── Feedback ─────────────────────────────────────────────────────────
        st.markdown("---")
        fb_col1, fb_col2, fb_col3 = st.columns([1, 1, 4])
        query_id = result.get("query_id", "")
        if fb_col1.button("👍 Helpful", key="thumb_up"):
            post("/feedback", json={
                "query_id": query_id, "rating": 1,
                "user_id": st.session_state.get("user_id", "anonymous")
            })
            st.success("Thank you for your feedback!")
        if fb_col2.button("👎 Not helpful", key="thumb_down"):
            post("/feedback", json={
                "query_id": query_id, "rating": -1,
                "user_id": st.session_state.get("user_id", "anonymous")
            })
            st.info("Feedback recorded. We'll improve.")

    elif submit:
        st.warning("Please enter a query before submitting.")
