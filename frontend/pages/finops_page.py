"""
frontend/pages/finops_page.py
──────────────────────────────
FinOps cost tracking dashboard.
Shows total spend, cost by model, cache savings, query history.
"""

import plotly.express as px
import plotly.graph_objects as go
import pandas as pd
import streamlit as st
from frontend.api_client import get


def render():
    st.markdown('<div class="main-header">💰 FinOps Cost Dashboard</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="sub-header">Real-time cost tracking by model, query complexity, '
        'and team. See exactly where every rupee of AI spend goes.</div>',
        unsafe_allow_html=True,
    )

    col1, col2 = st.columns([1, 4])
    with col1:
        days = st.selectbox("Time range", [7, 14, 30, 90], index=2, format_func=lambda x: f"Last {x} days")
    with col2:
        st.button("🔄 Refresh")

    data = get(f"/finops/summary?days={days}")

    if data is None:
        st.error("Cannot connect to backend.")
        _show_demo_data()
        return

    # ── Top KPIs ──────────────────────────────────────────────────────────────
    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Total Cost (INR)", f"₹{data.get('total_cost_inr', 0):.2f}")
    m2.metric("Total Queries", data.get("total_queries", 0))
    m3.metric("Avg Cost/Query", f"₹{data.get('avg_cost_per_query_inr', 0):.4f}")
    m4.metric("Cache Hit Rate", f"{data.get('cache_hit_rate', 0)*100:.1f}%")
    m5.metric("Saved by Cache", f"₹{data.get('cost_saved_by_cache_inr', 0):.4f}")

    st.markdown("---")

    col_left, col_right = st.columns(2)

    # ── Cost by Model ─────────────────────────────────────────────────────────
    with col_left:
        st.markdown("#### 🤖 Cost by Model")
        model_costs = data.get("cost_by_model", {})
        if model_costs:
            df_models = pd.DataFrame(
                [(k, v) for k, v in model_costs.items()],
                columns=["Model", "Cost (INR)"]
            ).sort_values("Cost (INR)", ascending=False)
            fig = px.bar(
                df_models, x="Model", y="Cost (INR)",
                color="Model",
                title="Cost by AI Model",
                color_discrete_sequence=px.colors.qualitative.Set3,
            )
            fig.update_layout(showlegend=False, height=350)
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No cost data yet. Submit some queries first.")

    # ── Cost over Time ────────────────────────────────────────────────────────
    with col_right:
        st.markdown("#### 📈 Daily Cost Trend")
        cost_by_day = data.get("cost_by_day", [])
        if cost_by_day:
            df_days = pd.DataFrame(cost_by_day)
            fig2 = px.line(
                df_days, x="date", y="cost_inr",
                title=f"Daily AI Spend — Last {days} Days",
                labels={"cost_inr": "Cost (INR)", "date": "Date"},
                markers=True,
            )
            fig2.update_traces(line_color="#4f46e5")
            fig2.update_layout(height=350)
            st.plotly_chart(fig2, use_container_width=True)
        else:
            st.info("No daily cost data yet.")

    # ── Cost by Model — Pie ───────────────────────────────────────────────────
    st.markdown("---")
    col3, col4 = st.columns(2)

    with col3:
        st.markdown("#### 🥧 Cost Distribution")
        if model_costs:
            fig3 = px.pie(
                values=list(model_costs.values()),
                names=list(model_costs.keys()),
                title="Spend Share by Model",
                hole=0.4,
            )
            fig3.update_layout(height=300)
            st.plotly_chart(fig3, use_container_width=True)

    # ── Top Expensive Queries ─────────────────────────────────────────────────
    with col4:
        st.markdown("#### 💸 Most Expensive Queries")
        top = data.get("top_expensive_queries", [])
        if top:
            df_top = pd.DataFrame(top)
            cols_to_show = [c for c in ["query", "cost_inr", "model", "complexity"] if c in df_top.columns]
            st.dataframe(
                df_top[cols_to_show].rename(columns={
                    "query": "Query",
                    "cost_inr": "Cost (₹)",
                    "model": "Model",
                    "complexity": "Complexity",
                }),
                use_container_width=True, height=280,
            )
        else:
            st.info("No query data yet.")

    # ── Cache savings ─────────────────────────────────────────────────────────
    st.markdown("---")
    st.markdown("#### 🚀 Cache ROI")
    cache_rate = data.get("cache_hit_rate", 0)
    savings = data.get("cost_saved_by_cache_inr", 0)

    gauge = go.Figure(go.Indicator(
        mode="gauge+number+delta",
        value=cache_rate * 100,
        title={"text": "Cache Hit Rate (%)"},
        delta={"reference": 30},
        gauge={
            "axis": {"range": [0, 100]},
            "bar": {"color": "#4f46e5"},
            "steps": [
                {"range": [0, 30], "color": "#fee2e2"},
                {"range": [30, 60], "color": "#fef3c7"},
                {"range": [60, 100], "color": "#dcfce7"},
            ],
            "threshold": {"line": {"color": "red", "width": 4}, "thickness": 0.75, "value": 90},
        },
    ))
    gauge.update_layout(height=250)
    st.plotly_chart(gauge, use_container_width=True)
    st.caption(
        f"💡 The semantic cache has saved an estimated **₹{savings:.4f}** "
        f"by serving {data.get('total_queries',0) * cache_rate:.0f} cached responses."
    )


def _show_demo_data():
    """Display demo/placeholder charts when backend is unavailable."""
    st.info("📊 Showing demo data — connect backend to see live metrics.")
    import numpy as np
    dates = pd.date_range(end=pd.Timestamp.now(), periods=14, freq="D")
    df = pd.DataFrame({"date": dates.strftime("%Y-%m-%d"), "cost_inr": np.random.exponential(2, 14)})
    fig = px.line(df, x="date", y="cost_inr", title="Demo: Daily Cost Trend", markers=True)
    st.plotly_chart(fig, use_container_width=True)
