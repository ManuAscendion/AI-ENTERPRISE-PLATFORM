"""
frontend/pages/document_page.py
─────────────────────────────────
Document upload and management interface.
"""

import streamlit as st
from frontend.api_client import delete, get, post
import httpx


def render():
    st.markdown('<div class="main-header">📄 Document Management</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="sub-header">Upload company documents to the knowledge base. '
        'Supported: PDF, Word, Excel, PowerPoint, CSV, TXT, Markdown, URLs.</div>',
        unsafe_allow_html=True,
    )

    user_id = st.session_state.get("user_id", "anonymous")
    backend_url = st.session_state.get("backend_url", "http://localhost:8000")

    tab1, tab2, tab3 = st.tabs(["📁 Upload File", "🌐 Upload URL", "📋 My Documents"])

    # ── Tab 1: File Upload ────────────────────────────────────────────────────
    with tab1:
        st.markdown("### Upload Document")
        uploaded_file = st.file_uploader(
            "Choose a file",
            type=["pdf", "docx", "doc", "xlsx", "xls", "pptx", "ppt", "csv", "txt", "md"],
            help="Max file size: 50MB. Larger files will be chunked automatically.",
        )

        if uploaded_file:
            col1, col2 = st.columns([2, 1])
            col1.markdown(f"**File:** `{uploaded_file.name}` ({uploaded_file.size:,} bytes)")

            if col2.button("⬆️ Ingest Document", type="primary"):
                with st.spinner(f"Ingesting `{uploaded_file.name}`..."):
                    try:
                        resp = httpx.post(
                            f"{backend_url}/documents/upload",
                            files={"file": (uploaded_file.name, uploaded_file.getvalue(), uploaded_file.type or "application/octet-stream")},
                            data={"user_id": user_id},
                            timeout=120,
                        )
                        resp.raise_for_status()
                        result = resp.json()

                        if result.get("status") == "ready":
                            st.success(
                                f"✅ **{result['filename']}** ingested successfully!  \n"
                                f"Created **{result['chunk_count']}** searchable chunks."
                            )
                        else:
                            st.warning(f"⚠️ Partial ingestion: {result.get('message')}")
                    except Exception as e:
                        st.error(f"Upload failed: {e}")

    # ── Tab 2: URL Upload ─────────────────────────────────────────────────────
    with tab2:
        st.markdown("### Ingest from URL")
        url_input = st.text_input(
            "Enter URL",
            placeholder="https://example.com/annual-report.pdf",
        )

        if st.button("🌐 Ingest URL", type="primary"):
            if url_input.strip():
                with st.spinner(f"Fetching and ingesting `{url_input}`..."):
                    result = post(
                        f"/documents/upload-url?url={url_input}&user_id={user_id}"
                    )
                    if result:
                        if result.get("status") == "ready":
                            st.success(
                                f"✅ URL ingested! Created **{result['chunk_count']}** chunks."
                            )
                        else:
                            st.warning(result.get("message", "Partial ingestion"))
            else:
                st.warning("Please enter a URL.")

    # ── Tab 3: Document List ──────────────────────────────────────────────────
    with tab3:
        st.markdown("### Uploaded Documents")
        refresh = st.button("🔄 Refresh")

        docs = get(f"/documents/list?user_id={user_id}")

        if docs is None:
            st.warning("Could not connect to backend.")
        elif len(docs) == 0:
            st.info("No documents uploaded yet. Upload your first document above.")
        else:
            st.caption(f"Total: **{len(docs)}** documents")

            for doc in docs:
                with st.container():
                    col1, col2, col3, col4, col5 = st.columns([3, 1, 1, 1, 1])
                    col1.markdown(f"**{doc['filename']}**")
                    col2.caption(doc.get("file_type", "?").upper())
                    col3.caption(f"{doc.get('chunk_count', 0)} chunks")
                    col4.caption(
                        "✅ Ready" if doc.get("status") == "ready" else f"⚠️ {doc.get('status')}"
                    )
                    if col5.button("🗑️", key=f"del_{doc['document_id']}", help="Delete document"):
                        result = delete(f"/documents/{doc['document_id']}")
                        if result:
                            st.success("Document deleted.")
                            st.rerun()
                    st.markdown("---")

    # ── Tips ──────────────────────────────────────────────────────────────────
    with st.expander("💡 Tips for best results"):
        st.markdown("""
- **PDF reports**: Financial reports, strategy documents, annual reports work best.
- **Word docs**: Meeting minutes, policy documents, contracts.
- **Excel**: Structured data tables, financial models — extract key numbers.
- **PowerPoint**: Slides with strategic content; text-heavy slides work best.
- **Larger = better context**: More document coverage = more accurate answers.
- **Naming matters**: Use descriptive filenames — they appear in source citations.
        """)
