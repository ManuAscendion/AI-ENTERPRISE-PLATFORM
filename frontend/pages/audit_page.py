"""
frontend/pages/audit_page.py
──────────────────────────────
Permanent audit log of all governance decisions.
"""

import pandas as pd
import streamlit as st
from frontend.api_client import get


def render():
    st.markdown('<div class="main-header">📋 Governance Audit Log</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="sub-header">Immutable record of all compliance decisions — '
        'reviewer identity, timestamp, action taken, query details.</div>',
        unsafe_allow_html=True,
    )

    col1, col2, col3 = st.columns([1, 1, 3])
    with col1:
        filter_action = st.selectbox("Filter by action", ["All", "approved", "rejected"])
    with col2:
        st.button("🔄 Refresh")

    entries = get("/governance/audit?limit=200")

    if entries is None:
        st.error("Cannot connect to backend.")
        return

    if len(entries) == 0:
        st.info("No governance decisions recorded yet.")
        return

    # Filter
    if filter_action != "All":
        entries = [e for e in entries if e.get("action") == filter_action]

    st.caption(f"Showing **{len(entries)}** audit records")

    # Summary metrics
    m1, m2, m3, m4 = st.columns(4)
    total = len(entries)
    approved = sum(1 for e in entries if e.get("action") == "approved")
    rejected = sum(1 for e in entries if e.get("action") == "rejected")
    m1.metric("Total Decisions", total)
    m2.metric("Approved", approved, delta=None)
    m3.metric("Rejected", rejected, delta=None)
    m4.metric("Approval Rate", f"{approved/total*100:.0f}%" if total > 0 else "N/A")

    st.markdown("---")

    # Table view
    df_data = []
    for e in entries:
        df_data.append({
            "Timestamp": e.get("reviewed_at", "")[:19] if e.get("reviewed_at") else "N/A",
            "Action": "✅ APPROVED" if e.get("action") == "approved" else "❌ REJECTED",
            "Query Preview": e.get("query_preview", "")[:80],
            "Risk Level": e.get("risk_level", "").upper(),
            "Triggered Rule": e.get("triggered_rule", ""),
            "Reviewer": e.get("reviewer_id", ""),
            "Note": e.get("reviewer_note", "")[:60],
            "Governance ID": e.get("governance_id", "")[:16],
        })

    df = pd.DataFrame(df_data)
    st.dataframe(df, use_container_width=True, height=500)

    # Export
    csv = df.to_csv(index=False)
    st.download_button(
        "📥 Export as CSV",
        data=csv,
        file_name="audit_log.csv",
        mime="text/csv",
    )

    # Detailed view
    st.markdown("### 🔍 Detailed Record View")
    for i, entry in enumerate(entries[:20]):  # show top 20 in detail
        action_icon = "✅" if entry.get("action") == "approved" else "❌"
        with st.expander(
            f"{action_icon} {entry.get('reviewed_at', '')[:16]} | "
            f"Risk: {entry.get('risk_level', '').upper()} | "
            f"Reviewer: {entry.get('reviewer_id', 'N/A')}"
        ):
            st.markdown(f"**Query:** {entry.get('query_preview', 'N/A')}")
            st.markdown(f"**Action:** {entry.get('action', '').upper()}")
            st.markdown(f"**Triggered Rule:** `{entry.get('triggered_rule', 'N/A')}`")
            st.markdown(f"**Reviewer Note:** {entry.get('reviewer_note', 'None')}")
            st.caption(f"Governance ID: `{entry.get('governance_id')}`")
            st.caption(f"Query ID: `{entry.get('query_id')}`")
