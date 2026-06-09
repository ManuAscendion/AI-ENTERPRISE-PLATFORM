"""
frontend/pages/memory_page.py
──────────────────────────────
User long-term memory viewer and manager.
"""

import streamlit as st
from frontend.api_client import delete, get


def render():
    st.markdown('<div class="main-header">🧠 User Memory Manager</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="sub-header">Long-term context remembered across sessions. '
        'The AI personalises responses based on your role, department, and preferences.</div>',
        unsafe_allow_html=True,
    )

    user_id = st.session_state.get("user_id", "anonymous")

    col1, col2 = st.columns([2, 1])
    with col1:
        lookup_user = st.text_input("Look up user ID", value=user_id)
    with col2:
        st.markdown("")
        st.button("🔍 Load Memories")

    memories_resp = get(f"/memory/{lookup_user}")

    if memories_resp is None:
        st.warning("Could not load memories.")
        return

    memories = memories_resp.get("memories", [])

    if not memories:
        st.info(
            f"No memories stored for **{lookup_user}** yet.  \n\n"
            "💡 **How to create memories:** Simply tell the AI about yourself in a query.  \n"
            "Example: *'I am the CFO and want to understand our Q3 cost structure'*  \n"
            "The system will automatically remember your role for future sessions."
        )
    else:
        st.success(f"Found **{len(memories)}** memory items for `{lookup_user}`")
        st.markdown("---")

        for mem in memories:
            with st.container():
                col1, col2, col3 = st.columns([1, 3, 1])
                col1.markdown(f"**{mem.get('memory_key', '').replace('_', ' ').title()}**")
                col2.markdown(mem.get("memory_value", ""))
                col3.caption(f"Confidence: {mem.get('confidence', 1.0):.0%}")
                st.markdown("---")

    # Clear memories
    st.markdown("---")
    st.markdown("### ⚠️ Danger Zone")
    if st.button("🗑️ Clear All Memories", type="secondary"):
        confirm = st.checkbox(f"Confirm: delete all memories for `{lookup_user}`?")
        if confirm:
            result = delete(f"/memory/{lookup_user}")
            if result:
                st.success("All memories cleared.")
                st.rerun()

    # How it works
    with st.expander("ℹ️ How long-term memory works"):
        st.markdown("""
**Memory is extracted automatically** from your queries using pattern matching.

When you say something like:
- *"I am the CFO"* → stores `role: cfo`
- *"I work in the engineering team"* → stores `department: engineering team`
- *"I'm focused on cost optimisation"* → stores `focus_area: cost optimisation`

**How it personalises responses:**
On every new query, stored memories are injected into the system prompt:
```
User context — role: cfo
User context — department: finance
```
This means the AI frames answers appropriately for your role without
you having to repeat yourself.

**Privacy:** Memories are stored per User ID in your private database instance.
        """)
