"""
frontend/pages/governance_page.py
───────────────────────────────────
Human-in-the-loop governance review queue.
Compliance reviewers see pending high-risk queries and approve/reject.
"""

import streamlit as st
from frontend.api_client import get, post


def render():
    st.markdown('<div class="main-header">🛡️ Governance Review Queue</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="sub-header">Review and approve or reject queries flagged as high-risk '
        'or containing sensitive content. Every decision is permanently audit-logged.</div>',
        unsafe_allow_html=True,
    )

    reviewer_id = st.text_input(
        "Reviewer ID", value="compliance_reviewer_01", key="reviewer_id"
    )

    col1, col2 = st.columns([1, 4])
    with col1:
        st.button("🔄 Refresh Queue")

    pending = get("/governance/pending")

    if pending is None:
        st.error("❌ Cannot connect to backend. Is it running?")
        return

    if len(pending) == 0:
        st.success("✅ Queue is empty — no queries awaiting review.")
        st.balloons()
        return

    st.markdown(f"### 📬 {len(pending)} queries awaiting review")
    st.markdown("---")

    for item in pending:
        risk_level = item.get("risk_level", "unknown")
        risk_color = {"low": "🟢", "medium": "🟡", "high": "🔴"}.get(risk_level, "⚪")

        with st.container():
            header_col1, header_col2, header_col3, header_col4 = st.columns([3, 1, 1, 1])
            header_col1.markdown(f"**Governance ID:** `{item['governance_id'][:16]}...`")
            header_col2.markdown(f"Risk: {risk_color} **{risk_level.upper()}**")
            header_col3.markdown(f"PII: {'⚠️ YES' if item.get('pii_detected') else '✅ None'}")
            header_col4.caption(item.get("created_at", "")[:19] if item.get("created_at") else "")

            st.markdown("**Query:**")
            st.info(item.get("query_preview", "N/A"))

            col_detail1, col_detail2 = st.columns(2)
            with col_detail1:
                st.caption(f"**Triggered rule:** `{item.get('triggered_rule', 'N/A')}`")
                if item.get("pii_types"):
                    st.caption(f"**PII types detected:** {', '.join(item['pii_types'])}")
            with col_detail2:
                st.caption(f"**Risk summary:** {item.get('risk_summary', '')}")

            reviewer_note = st.text_input(
                "Reviewer note (optional)",
                placeholder="Reason for approval or rejection...",
                key=f"note_{item['governance_id']}",
            )

            btn_col1, btn_col2, _ = st.columns([1, 1, 3])
            gid = item["governance_id"]

            if btn_col1.button(
                "✅ Approve", type="primary", key=f"approve_{gid}"
            ):
                result = post("/governance/action", json={
                    "governance_id": gid,
                    "action": "approved",
                    "reviewer_id": reviewer_id,
                    "reviewer_note": reviewer_note,
                })
                if result:
                    st.success(f"✅ Approved — {result.get('message', '')}")
                    st.rerun()

            if btn_col2.button(
                "❌ Reject", type="secondary", key=f"reject_{gid}"
            ):
                result = post("/governance/action", json={
                    "governance_id": gid,
                    "action": "rejected",
                    "reviewer_id": reviewer_id,
                    "reviewer_note": reviewer_note or "Rejected by compliance reviewer.",
                })
                if result:
                    st.warning(f"❌ Rejected — query will not be processed.")
                    st.rerun()

            st.markdown("---")
