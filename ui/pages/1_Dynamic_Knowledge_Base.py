"""Task 1 Streamlit Page - Dynamic Knowledge Base & Periodic Ingestion."""
import os
import sys
import streamlit as st

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import api, setup  # noqa: E402

setup(
    "Dynamic Knowledge Base",
    "Task 1 · Periodic incremental ingestion · PostgreSQL truth & metadata · FAISS vectorstore · Grounded RAG",
    "📚",
    "#1e3a8a",
    "#3b82f6",
)

if "t1_messages" not in st.session_state:
    st.session_state.t1_messages = []

# Sidebar for source management and ingestion triggers
with st.sidebar:
    st.header("⚙️ Ingestion & Sources")
    sources_data = api("GET", "/ingestion/sources") or []
    
    source_names = {f"{s['name']} (ID {s['id']})": s["id"] for s in sources_data}
    selected_source_label = st.selectbox("Select Source", list(source_names.keys()) if source_names else ["(No sources)"])
    selected_source_id = source_names.get(selected_source_label) if source_names else None
    
    col_trig, col_stat = st.columns(2)
    if col_trig.button("⚡ Trigger Ingestion", use_container_width=True, disabled=selected_source_id is None):
        with st.spinner("Starting background ingestion..."):
            res = api("POST", f"/ingestion/{selected_source_id}/trigger")
            if res:
                st.success(res.get("message", "Ingestion triggered!"))
                st.rerun()

    if col_stat.button("🔄 Refresh Status", use_container_width=True):
        st.rerun()

    st.divider()
    st.header("📊 Active Sources")
    for s in sources_data:
        st.markdown(
            f'<div class="card"><b>{s["name"]}</b> ({s["type"]})<br>'
            f'<span class="pill">Docs: {s["document_count"]}</span>'
            f'<span class="pill">Chunks: {s["chunk_count"]}</span>'
            f'<span class="pill">{"🟢 Active" if s["enabled"] else "🔴 Disabled"}</span></div>',
            unsafe_allow_html=True,
        )

tab_chat, tab_search, tab_runs = st.tabs(["💬 Knowledge Chat", "🔎 Semantic Search", "📋 Ingestion History"])

# ------------------------------------------------------------------ Tab 1: Chat
with tab_chat:
    top_c1, top_c2 = st.columns([4, 1])
    top_c1.caption("Ask questions grounded strictly in the dynamically ingested documents. Responses cite source chunks.")
    if top_c2.button("🗑️ Clear Chat", key="clear_t1"):
        st.session_state.t1_messages = []
        st.rerun()

    for msg in st.session_state.t1_messages:
        with st.chat_message(msg["role"], avatar="🧑" if msg["role"] == "user" else "📚"):
            st.markdown(msg["content"])
            if msg.get("sources"):
                with st.expander(f"📑 Citations ({len(msg['sources'])})", expanded=False):
                    for idx, src in enumerate(msg["sources"], 1):
                        st.caption(f"[{idx}] **{src.get('title', 'Unknown')}** (Source: `{src.get('source_name', 'General')}` · Chunk ID: `{src.get('chunk_id')}`)")

    if prompt := st.chat_input("e.g. What is the warranty policy for the SmartWidget?"):
        st.session_state.t1_messages.append({"role": "user", "content": prompt})
        with st.chat_message("user", avatar="🧑"):
            st.markdown(prompt)

        with st.chat_message("assistant", avatar="📚"):
            with st.spinner("Searching knowledge base & generating answer..."):
                res = api("POST", "/knowledge/query", json={"query": prompt})
            if res:
                st.markdown(res["answer"])
                if res.get("sources"):
                    with st.expander(f"📑 Citations ({len(res['sources'])})", expanded=False):
                        for idx, src in enumerate(res["sources"], 1):
                            st.caption(f"[{idx}] **{src.get('title', 'Unknown')}** (Source: `{src.get('source_name', 'General')}` · Chunk ID: `{src.get('chunk_id')}`)")
                st.session_state.t1_messages.append({"role": "assistant", "content": res["answer"], "sources": res.get("sources", [])})

# ------------------------------------------------------------------ Tab 2: Search
with tab_search:
    st.caption("Inspect raw vector embeddings and similarity scores directly against the FAISS index.")
    search_q = st.text_input("Semantic search query", placeholder="SmartWidget power button troubleshooting", key="t1_search_q")
    top_k = st.slider("Top-k passages", 1, 10, 5, key="t1_top_k")
    if search_q:
        with st.spinner("Computing query embeddings & searching FAISS..."):
            res = api("POST", "/knowledge/search", json={"query": search_q, "top_k": top_k})
        if res and res.get("results"):
            st.caption(f"Retrieved {len(res['results'])} matching passages above relevance threshold:")
            for i, r in enumerate(res["results"], 1):
                st.markdown(
                    f'<div class="card"><b>[{i}] {r["document_title"]}</b> · <i>{r["source_name"]}</i> '
                    f'<span class="pill">Cosine Similarity: {r["score"]:.3f}</span><br>'
                    f'<div style="margin-top:6px; font-size:0.9rem;">{r["content"]}</div></div>',
                    unsafe_allow_html=True,
                )
        elif res:
            st.info("No documents met the relevance similarity threshold for this query.")

# ------------------------------------------------------------------ Tab 3: Runs
with tab_runs:
    st.subheader("Recent Ingestion Runs")
    status_data = api("GET", "/ingestion/status?limit=15")
    if status_data and status_data.get("runs"):
        for r in status_data["runs"]:
            started = r.get("started_at", "N/A")
            status_badge = "🟢 Completed" if r.get("status") == "completed" else "🟡 Running" if r.get("status") == "running" else "🔴 Failed"
            st.markdown(
                f'<div class="card"><b>Run #{r.get("id")}</b> · Source ID {r.get("source_id")} · {status_badge}<br>'
                f'<small>Started: {started} | Docs Found: {r.get("docs_found", 0)} | '
                f'New: {r.get("docs_new", 0)} | Modified: {r.get("docs_modified", 0)} | '
                f'Deleted: {r.get("docs_deleted", 0)} | Unchanged: {r.get("docs_unchanged", 0)}</small></div>',
                unsafe_allow_html=True,
            )
    else:
        st.info("No ingestion runs recorded yet. Click 'Trigger Ingestion' in the sidebar.")
