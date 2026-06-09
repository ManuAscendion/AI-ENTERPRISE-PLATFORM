"""
frontend/pages/evaluation_page.py
───────────────────────────────────
TruLens RAG Triad evaluation runner and results display.
"""

import plotly.express as px
import plotly.graph_objects as go
import pandas as pd
import streamlit as st
from frontend.api_client import get, post


def _score_color(score: float) -> str:
    if score >= 0.75:
        return "🟢"
    elif score >= 0.50:
        return "🟡"
    return "🔴"


def render():
    st.markdown('<div class="main-header">🧪 RAG Evaluation Framework</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="sub-header">TruLens RAG Triad evaluation: Answer Relevance, '
        'Context Relevance, Groundedness. Run against your document corpus.</div>',
        unsafe_allow_html=True,
    )

    tab1, tab2 = st.tabs(["🚀 Run Evaluation", "📊 Evaluation History"])

    with tab1:
        st.markdown("### Configure Evaluation")
        st.info(
            "The evaluation runner will query your uploaded documents using the built-in "
            "test set (or your custom queries below) and score each response on the RAG Triad."
        )

        use_custom = st.checkbox("Use custom queries")
        custom_queries = []
        if use_custom:
            raw = st.text_area(
                "Enter queries (one per line)",
                placeholder="What is the revenue target for Q3?\nWhat HR policies apply to remote workers?",
                height=150,
            )
            if raw.strip():
                custom_queries = [{"query": q.strip()} for q in raw.strip().split("\n") if q.strip()]
                st.caption(f"{len(custom_queries)} custom queries ready")

        col1, col2 = st.columns([1, 3])
        run_eval = col1.button("▶️ Run Evaluation", type="primary")

        if run_eval:
            with st.spinner("Running TruLens evaluation... this may take a few minutes"):
                payload = custom_queries if custom_queries else None
                result = post(
                    "/eval/run",
                    json=payload,
                )

            if result:
                st.success("✅ Evaluation complete!")
                _display_eval_results(result)
            else:
                st.error("Evaluation failed. Check backend logs.")

    with tab2:
        st.markdown("### Evaluation History")
        st.button("🔄 Refresh")

        history = get("/eval/history")
        if not history:
            st.info("No evaluation runs yet.")
            return

        df = pd.DataFrame(history)
        if "created_at" in df.columns:
            df["created_at"] = df["created_at"].str[:19]

        display_cols = [c for c in [
            "run_name", "total_queries",
            "avg_answer_relevance", "avg_context_relevance", "avg_groundedness",
            "created_at"
        ] if c in df.columns]

        st.dataframe(df[display_cols], use_container_width=True)

        # Trend charts
        if len(df) > 1 and "avg_groundedness" in df.columns:
            fig = go.Figure()
            for metric, color in [
                ("avg_answer_relevance", "#4f46e5"),
                ("avg_context_relevance", "#0ea5e9"),
                ("avg_groundedness", "#16a34a"),
            ]:
                if metric in df.columns:
                    fig.add_trace(go.Scatter(
                        x=df.index,
                        y=df[metric],
                        mode="lines+markers",
                        name=metric.replace("avg_", "").replace("_", " ").title(),
                        line=dict(color=color),
                    ))
            fig.update_layout(
                title="RAG Triad Scores Over Evaluation Runs",
                yaxis_range=[0, 1],
                height=350,
            )
            st.plotly_chart(fig, use_container_width=True)


def _display_eval_results(result: dict):
    """Display a single evaluation run's results."""
    st.markdown("---")
    st.markdown(f"### Results — Run `{result.get('run_id', '')}`")

    # Summary gauges
    col1, col2, col3 = st.columns(3)

    for col, metric, label, color in [
        (col1, "avg_answer_relevance", "Answer Relevance", "#4f46e5"),
        (col2, "avg_context_relevance", "Context Relevance", "#0ea5e9"),
        (col3, "avg_groundedness", "Groundedness", "#16a34a"),
    ]:
        score = result.get(metric, 0)
        with col:
            gauge = go.Figure(go.Indicator(
                mode="gauge+number",
                value=score * 100,
                title={"text": label},
                gauge={
                    "axis": {"range": [0, 100]},
                    "bar": {"color": color},
                    "steps": [
                        {"range": [0, 40], "color": "#fee2e2"},
                        {"range": [40, 70], "color": "#fef3c7"},
                        {"range": [70, 100], "color": "#dcfce7"},
                    ],
                },
            ))
            gauge.update_layout(height=220, margin=dict(t=40, b=0))
            st.plotly_chart(gauge, use_container_width=True)

    # Per-query breakdown
    results_list = result.get("results", [])
    if results_list:
        st.markdown("### Per-Query Breakdown")
        df = pd.DataFrame(results_list)
        df["answer_relevance"] = df["answer_relevance"].apply(lambda x: f"{_score_color(x)} {x:.3f}")
        df["context_relevance"] = df["context_relevance"].apply(lambda x: f"{_score_color(x)} {x:.3f}")
        df["groundedness"] = df["groundedness"].apply(lambda x: f"{_score_color(x)} {x:.3f}")

        display_cols = [c for c in [
            "query", "answer_relevance", "context_relevance", "groundedness"
        ] if c in df.columns]
        st.dataframe(df[display_cols], use_container_width=True)

        # Worst performing queries
        raw_df = pd.DataFrame(result.get("results", []))
        if "groundedness" in raw_df.columns:
            worst = raw_df.nsmallest(3, "groundedness")
            st.markdown("#### ⚠️ Queries Needing Improvement (lowest groundedness)")
            for _, row in worst.iterrows():
                st.warning(
                    f"**Query:** {row['query']}  \n"
                    f"Groundedness: {row['groundedness']:.3f} | "
                    f"Answer Rel: {row['answer_relevance']:.3f}"
                )
