"""St. Luke's Medical Center & Research Institute — Hospital Portal with Bottom-Right AI Assistant."""
import os
import sys

import httpx
import pandas as pd
import plotly.express as px
import streamlit as st
import streamlit.components.v1 as components

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import API_BASE, CSS, api, get_asset_b64, highlight_entities, legend  # noqa: E402

st.set_page_config(
    page_title="St. Luke's Medical Center & Research Institute",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="collapsed",
)
st.markdown(CSS, unsafe_allow_html=True)

if "chat_open" not in st.session_state:
    st.session_state.chat_open = False

# ------------------------------------------------------------------ Top Hospital Navbar
st.markdown(
    """
<div class="hosp-nav">
    <div class="hosp-brand">
        <div class="hosp-cross">✚</div>
        <div>
            <div class="hosp-title">St. Luke's Medical Center</div>
            <div class="hosp-subtitle">Clinical Care · Diagnostic Imaging · Biomedical & AI Research Institute</div>
        </div>
    </div>
    <div class="hosp-links">
        <span>Departments</span>
        <span>Patient & Visitor Guide</span>
        <span>Medical Devices</span>
        <span>Clinical Research</span>
        <span class="hosp-emergency">🚑 24/7 Emergency: 108 / 911</span>
    </div>
</div>
""",
    unsafe_allow_html=True,
)

# ------------------------------------------------------------------ Floating Bottom-Right Chatbot Icon
fab_container = st.container()
with fab_container:
    st.markdown('<div class="chatbot-fab-anchor"></div>', unsafe_allow_html=True)
    fab_label = "✕ Close AI Assistant" if st.session_state.chat_open else "💬 Hospital AI Assistant"
    if st.button(fab_label, key="fab_toggle_btn"):
        st.session_state.chat_open = not st.session_state.chat_open
        st.rerun()


# ================================================================== AI ASSISTANT DRAWER / WORKSPACE
if st.session_state.chat_open:
    st.markdown(
        """
    <div class="chatbot-shell-header">
        <div>
            <div style="font-size: 1.25rem; font-weight: 700;">🩺 St. Luke's Clinical & Research AI Assistant</div>
            <div style="font-size: 0.85rem; opacity: 0.92;">
                Unified Hospital Knowledge Base · Visual Device Inspection · NIH MedQuAD Clinical Q&A · arXiv Research Expert
            </div>
        </div>
        <div style="font-size: 0.8rem; background: rgba(255,255,255,0.18); padding: 4px 12px; border-radius: 999px;">
            🟢 Multi-Capability Assistant Active
        </div>
    </div>
    """,
        unsafe_allow_html=True,
    )

    tab_t3, tab_t1, tab_t2, tab_t4, tab_sys = st.tabs([
        "🩺 Medical Q&A (MedQuAD)",
        "🏥 Hospital & Device KB (Dynamic RAG)",
        "📷 Visual & Device Scan (Multimodal)",
        "🔬 Research & Paper Expert (arXiv)",
        "⚡ System Health",
    ])

    # -------------------------------------------------------------- TAB 3: MEDICAL Q&A (MedQuAD)
    with tab_t3:
        QTYPES = [
            "(any)", "information", "symptoms", "treatment", "causes", "exams and tests",
            "prevention", "outlook", "inheritance", "genetic changes", "frequency",
            "susceptibility", "complications", "stages", "research", "considerations",
        ]
        SOURCES = {
            "(any)": None,
            "NIH Genetic & Rare Diseases (GARD)": "GARD",
            "Genetics Home Reference": "GHR",
            "National Cancer Institute": "CancerGov",
            "MedlinePlus": "MPlusHealthTopics",
            "NIDDK": "NIDDK",
            "NINDS": "NINDS",
            "NIHSeniorHealth": "NIHSeniorHealth",
            "NHLBI": "NHLBI",
            "CDC": "CDC",
        }
        MED_EXAMPLES = [
            "What are the symptoms of glaucoma?",
            "How is type 2 diabetes treated?",
            "What causes high blood pressure?",
            "I have a headache and fever, what could cause this?",
            "How to diagnose Parkinson's disease?",
            "Is Huntington disease inherited?",
        ]

        if "med_msgs" not in st.session_state:
            st.session_state.med_msgs = []

        c_set1, c_set2, c_set3, c_set4, c_set5 = st.columns([1.3, 1.2, 1.5, 1.5, 1.0])
        mode = c_set1.selectbox(
            "Answer Mode",
            ["extractive", "generative"],
            help="Extractive returns verbatim NIH clinical text. Generative summarizes top passages with citations.",
        )
        top_k_med = c_set2.slider("Retrieved Passages", 1, 10, 5, key="med_topk")
        qtype = c_set3.selectbox("Clinical Category", QTYPES, key="med_qtype")
        source = c_set4.selectbox("NIH Source Filter", list(SOURCES), key="med_source")
        show_debug = c_set5.toggle("Rank Internals", value=False, key="med_debug")

        st.markdown(f"**Clinical NER Legend:** {legend()}", unsafe_allow_html=True)

        ex_cols = st.columns(3)
        clicked_med = None
        for i, ex in enumerate(MED_EXAMPLES):
            if ex_cols[i % 3].button(ex, key=f"med_ex_{i}", use_container_width=True):
                clicked_med = ex

        def render_medical(res: dict, debug_flag: bool):
            if res["mode"] == "emergency":
                st.error(res["answer"])
                return
            m = [
                f'<span class="metric">🎯 Intent: <b>{res["intent_label"]}</b> ({res["intent_confidence"]:.0%})</span>',
                f'<span class="metric">📈 Confidence: <b>{res["confidence"]:.0%}</b></span>',
                f'<span class="metric">🧠 Mode: <b>{res["mode"]}</b></span>',
                f'<span class="metric">⏱️ {res["latency_ms"]} ms</span>',
            ]
            st.markdown(f'<div class="metric-row">{"".join(m)}</div>', unsafe_allow_html=True)
            if res["mode"] == "no_answer":
                st.warning(res["answer"])
            else:
                st.markdown(res["answer"])
            groups = {k: v for k, v in res["entity_groups"].items() if v}
            if groups:
                st.markdown(
                    "**Detected Clinical Entities:** "
                    + " · ".join(f"**{k.title()}**: {', '.join(v)}" for k, v in groups.items())
                )
            if res["sources"]:
                with st.expander(f"📑 NIH Clinical Sources ({len(res['sources'])})", expanded=False):
                    for idx_s, s in enumerate(res["sources"], 1):
                        st.markdown(
                            f'<div class="card"><b>[{idx_s}] {s["question"]}</b><br>'
                            f'<span class="pill">{s["qtype"]}</span><span class="pill">{s["source_name"]}</span>'
                            f'<span class="pill">confidence {s["confidence"]:.0%}</span><br>'
                            f'<small>{s["answer_preview"][:300]}…</small><br>'
                            f'<a href="{s["url"]}" target="_blank">{s["url"]}</a></div>',
                            unsafe_allow_html=True,
                        )
                        if debug_flag:
                            st.caption(
                                f"Dense cosine={s['dense_score']} (rank {s['dense_rank']}) · "
                                f"BM25={s['bm25_score']} (rank {s['bm25_rank']})"
                            )
            if res.get("related_questions"):
                st.markdown("**Related Questions:** " + " · ".join(f"_{q}_" for q in res["related_questions"]))
            st.markdown(f'<div class="disclaimer">⚕️ {res["disclaimer"]}</div>', unsafe_allow_html=True)

        for msg in st.session_state.med_msgs:
            with st.chat_message(msg["role"], avatar="🧑" if msg["role"] == "user" else "🩺"):
                if msg["role"] == "user":
                    st.markdown(highlight_entities(msg["content"], msg.get("entities", [])), unsafe_allow_html=True)
                else:
                    render_medical(msg["res"], show_debug)

        col_in_med, col_clr_med = st.columns([6, 1])
        with col_clr_med:
            if st.button("🗑️ Clear", key="clr_med", use_container_width=True):
                st.session_state.med_msgs = []
                st.rerun()

        med_prompt = st.chat_input(
            "Ask a clinical question (e.g. 'What are the symptoms of glaucoma?')", key="med_chat_in"
        ) or clicked_med
        if med_prompt:
            with st.spinner("Searching NIH MedQuAD knowledge base…"):
                res = api(
                    "POST",
                    "/medical/ask",
                    json={
                        "question": med_prompt,
                        "mode": mode,
                        "top_k": top_k_med,
                        "qtype_filter": None if qtype == "(any)" else qtype,
                        "source_filter": SOURCES[source],
                    },
                )
            if res:
                st.session_state.med_msgs.append({"role": "user", "content": med_prompt, "entities": res["entities"]})
                st.session_state.med_msgs.append({"role": "assistant", "res": res})
                st.rerun()

    # -------------------------------------------------------------- TAB 1: DYNAMIC KNOWLEDGE BASE
    with tab_t1:
        if "t1_messages" not in st.session_state:
            st.session_state.t1_messages = []

        sub_t1_chat, sub_t1_search, sub_t1_sync = st.tabs([
            "💬 Hospital & Device Policy Chat",
            "🔎 Direct Vector Search (FAISS)",
            "🔄 Incremental Sync & Run History",
        ])

        with sub_t1_chat:
            t1_examples = [
                "What are the hospital visiting hours and ICU rules?",
                "What is the warranty policy for the SmartWidget Pro?",
                "How do I turn on the SmartWidget Pro patient monitor?",
            ]
            t1_ex_cols = st.columns(3)
            t1_clicked = None
            for idx_e, ex_q in enumerate(t1_examples):
                if t1_ex_cols[idx_e].button(ex_q, key=f"t1_ex_{idx_e}", use_container_width=True):
                    t1_clicked = ex_q

            for msg in st.session_state.t1_messages:
                with st.chat_message(msg["role"], avatar="🧑" if msg["role"] == "user" else "🏥"):
                    st.markdown(msg["content"])
                    if msg.get("sources"):
                        with st.expander(f"📑 Grounded Citations ({len(msg['sources'])})", expanded=False):
                            for idx, src in enumerate(msg["sources"], 1):
                                st.caption(
                                    f"[{idx}] **{src.get('title', 'Unknown')}** "
                                    f"(Source: `{src.get('source_name', 'General')}` · Chunk ID: `{src.get('chunk_id')}`)"
                                )

            t1_prompt = st.chat_input(
                "Ask about hospital visiting hours, emergency triage, or SmartWidget Pro support...",
                key="t1_chat_in",
            ) or t1_clicked
            if t1_prompt:
                st.session_state.t1_messages.append({"role": "user", "content": t1_prompt})
                with st.spinner("Retrieving hospital documentation & generating grounded response..."):
                    res = api("POST", "/knowledge/query", json={"query": t1_prompt})
                if res:
                    st.session_state.t1_messages.append({
                        "role": "assistant",
                        "content": res["answer"],
                        "sources": res.get("sources", []),
                    })
                    st.rerun()

            if st.session_state.t1_messages and st.button("🗑️ Clear Policy Chat", key="clear_t1_btn"):
                st.session_state.t1_messages = []
                st.rerun()

        with sub_t1_search:
            st.caption("Inspect raw 384-D vector embeddings and cosine similarity scores directly from FAISS.")
            sc1, sc2 = st.columns([4, 1])
            search_q = sc1.text_input(
                "Semantic query",
                placeholder="SmartWidget power button or ICU visiting hours",
                key="t1_search_q",
            )
            top_k_t1 = sc2.slider("Top-K", 1, 10, 5, key="t1_top_k")
            if search_q:
                res = api("POST", "/knowledge/search", json={"query": search_q, "top_k": top_k_t1})
                if res and res.get("results"):
                    for i, r in enumerate(res["results"], 1):
                        st.markdown(
                            f'<div class="card"><b>[{i}] {r["document_title"]}</b> · <i>{r["source_name"]}</i> '
                            f'<span class="pill">Cosine Similarity: {r["score"]:.3f}</span><br>'
                            f'<div style="margin-top:6px; font-size:0.9rem;">{r["content"]}</div></div>',
                            unsafe_allow_html=True,
                        )
                elif res:
                    st.info("No chunks met the minimum cosine similarity threshold (0.30).")

        with sub_t1_sync:
            sources_data = api("GET", "/ingestion/sources", silent=True) or []
            col_s1, col_s2 = st.columns([1, 2])
            with col_s1:
                st.markdown("#### ⚙️ Configured Sources")
                source_names = {f"{s['name']} (ID {s['id']})": s["id"] for s in sources_data}
                sel_label = st.selectbox(
                    "Select Document Source",
                    list(source_names.keys()) if source_names else ["(No sources)"],
                )
                sel_id = source_names.get(sel_label) if source_names else None
                if st.button("⚡ Trigger Incremental Ingestion", use_container_width=True, disabled=sel_id is None):
                    res = api("POST", f"/ingestion/{sel_id}/trigger")
                    if res:
                        st.success(res.get("message", "Incremental ingestion triggered!"))
                        st.rerun()
                for s in sources_data:
                    st.markdown(
                        f'<div class="card"><b>{s["name"]}</b> ({s["type"]})<br>'
                        f'<span class="pill">Active Docs: {s["document_count"]}</span>'
                        f'<span class="pill">FAISS Chunks: {s["chunk_count"]}</span>'
                        f'<span class="pill">{"🟢 Enabled" if s["enabled"] else "🔴 Disabled"}</span></div>',
                        unsafe_allow_html=True,
                    )
            with col_s2:
                st.markdown("#### 📋 Incremental Ingestion Audit Log")
                status_data = api("GET", "/ingestion/status?limit=10", silent=True)
                if status_data and status_data.get("runs"):
                    for r in status_data["runs"]:
                        badge = (
                            "🟢 Completed"
                            if r.get("status") == "completed"
                            else "🟡 Running"
                            if r.get("status") == "running"
                            else "🔴 Failed"
                        )
                        st.markdown(
                            f'<div class="card"><b>Run #{r.get("id")}</b> · Source ID {r.get("source_id")} · {badge}<br>'
                            f'<small>Started: {r.get("started_at", "N/A")} | Found: <b>{r.get("docs_found", 0)}</b> | '
                            f'New: <b>{r.get("docs_new", 0)}</b> | Modified: <b>{r.get("docs_modified", 0)}</b> | '
                            f'Deleted: <b>{r.get("docs_deleted", 0)}</b> | Unchanged: <b>{r.get("docs_unchanged", 0)}</b></small></div>',
                            unsafe_allow_html=True,
                        )
                else:
                    st.info("No ingestion runs logged yet.")

    # -------------------------------------------------------------- TAB 2: MULTIMODAL ASSISTANT
    with tab_t2:
        if "t2_messages" not in st.session_state:
            st.session_state.t2_messages = []
        if "t2_conv_id" not in st.session_state or not st.session_state.t2_conv_id:
            try:
                res_c = httpx.post(f"{API_BASE}/conversations", timeout=5)
                st.session_state.t2_conv_id = res_c.json().get("conversation_id")
            except Exception:
                st.session_state.t2_conv_id = None

        DEMO_IMG_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "demo_images")
        DEMO_IMAGES = {
            "(None — upload file below or ask text-only)": None,
            "📟 SmartWidget Pro Device Label (Clear)": "1_smartwidget_pro_label.png",
            "🌫️ Blurry Device Photo (Tests Ambiguity Check)": "2_blurry_device_photo.png",
            "⚠️ Brand FOOBAR-200 Unit (Tests Brand Conflict)": "3_brand_conflict_foobar200.png",
            "❤️ Cardiology Telemetry Suite": "4_dept_cardiology.jpg",
            "🧲 MRI Diagnostic Scanner": "4_dept_imaging.jpg",
        }

        mm_left, mm_right = st.columns([1.1, 2.3])
        with mm_left:
            st.markdown("#### 📷 Select or Upload Device Image")
            selected_demo_label = st.selectbox(
                "🎯 Option 1: Built-in Demo Image (Instant)",
                list(DEMO_IMAGES.keys()),
                index=1,
                key="mm_demo_select",
            )
            selected_demo_file = DEMO_IMAGES[selected_demo_label]

            st.caption("📂 Option 2: Direct PC File Picker (Bypasses Browser Axios)")
            pc_col1, pc_col2 = st.columns([2, 1])
            if pc_col1.button("📂 Choose Image from PC", use_container_width=True, key="mm_pc_pick"):
                try:
                    import tkinter as tk
                    from tkinter import filedialog
                    root = tk.Tk()
                    root.withdraw()
                    root.attributes("-topmost", True)
                    picked = filedialog.askopenfilename(
                        initialdir=DEMO_IMG_DIR if os.path.exists(DEMO_IMG_DIR) else "D:\\",
                        title="Select Device or Medical Image",
                        filetypes=[("Image files", "*.png *.jpg *.jpeg *.webp *.bmp")],
                    )
                    root.destroy()
                    if picked and os.path.exists(picked):
                        st.session_state.mm_direct_path = picked
                        st.rerun()
                except Exception as e:
                    st.error(f"Direct picker error: {e}")
            if pc_col2.button("✖ Clear File", use_container_width=True, key="mm_pc_clear"):
                st.session_state.mm_direct_path = None
                st.rerun()

            uploaded_file = st.file_uploader(
                "Option 3: Drag & dropupload (JPG, PNG, WEBP)",
                type=["jpg", "jpeg", "png", "webp"],
                key="mm_uploader",
            )

            active_img_bytes = None
            active_img_name = None
            active_img_mime = "image/png"

            if uploaded_file is not None:
                active_img_bytes = uploaded_file.getvalue()
                active_img_name = uploaded_file.name
                active_img_mime = uploaded_file.type or "image/png"
                st.image(active_img_bytes, caption=f"Uploaded: {active_img_name}", use_container_width=True)
            elif st.session_state.get("mm_direct_path") and os.path.exists(st.session_state["mm_direct_path"]):
                p_path = st.session_state["mm_direct_path"]
                with open(p_path, "rb") as f:
                    active_img_bytes = f.read()
                active_img_name = os.path.basename(p_path)
                active_img_mime = "image/jpeg" if active_img_name.lower().endswith((".jpg", ".jpeg")) else "image/png"
                st.image(active_img_bytes, caption=f"Loaded from PC: {active_img_name}", use_container_width=True)
            elif selected_demo_file:
                demo_path = os.path.join(DEMO_IMG_DIR, selected_demo_file)
                if os.path.exists(demo_path):
                    with open(demo_path, "rb") as f:
                        active_img_bytes = f.read()
                    active_img_name = selected_demo_file
                    active_img_mime = "image/jpeg" if selected_demo_file.endswith(".jpg") else "image/png"
                    st.image(active_img_bytes, caption=f"Selected Demo: {selected_demo_file}", use_container_width=True)

            st.caption(f"Conversation Session: `{st.session_state.t2_conv_id or 'Offline'}`")
            c_mm1, c_mm2 = st.columns(2)
            if c_mm1.button("🆕 New Session", use_container_width=True, key="mm_new_sess"):
                try:
                    res_c = httpx.post(f"{API_BASE}/conversations", timeout=5)
                    st.session_state.t2_conv_id = res_c.json().get("conversation_id")
                    st.session_state.t2_messages = []
                    st.rerun()
                except Exception as e:
                    st.error(f"Could not create session: {e}")
            if c_mm2.button("🗑️ Clear Chat", use_container_width=True, key="mm_clr"):
                st.session_state.t2_messages = []
                st.rerun()

            st.markdown(
                """
            <div class="card" style="font-size:0.82rem;">
                <b>💡 Why did Windows File Explorer show Error 0x8007016A?</b><br>
                Files inside your Windows <code>Pictures</code> folder are synced with OneDrive ("Available when online"). 
                Either pick from the <b>🎯 Quick Demo Image</b> dropdown above, or browse to 
                <code>D:\\Internship\\Task 1\\demo_images</code> which is 100% local on your D: drive!
            </div>
            """,
                unsafe_allow_html=True,
            )

        with mm_right:
            mm_ex_cols = st.columns(3)
            mm_clicked = None
            mm_examples = [
                "What product is shown and what is its warranty?",
                "How do I turn it on?",
                "I have brand ACME-100, does this match the image?",
            ]
            for idx_m, ex_m in enumerate(mm_examples):
                if mm_ex_cols[idx_m].button(ex_m, key=f"mm_ex_btn_{idx_m}", use_container_width=True):
                    mm_clicked = ex_m

            for msg in st.session_state.t2_messages:
                with st.chat_message(msg["role"], avatar="🧑" if msg["role"] == "user" else "🤖"):
                    st.markdown(msg["content"])
                    if msg.get("image_desc"):
                        st.info(f"👁️ **Extracted Visual Evidence:** {msg['image_desc']}")
                    if msg.get("clarification"):
                        st.warning("⚠️ Ambiguity Triage: Clarification required before answering.")
                    if msg.get("sources"):
                        with st.expander(f"📑 Retrieved KB Sources ({len(msg['sources'])})", expanded=False):
                            for idx, src in enumerate(msg["sources"], 1):
                                st.caption(
                                    f"[{idx}] **{src.get('title', 'Unknown')}** "
                                    f"({src.get('source_name', 'General')}) · Chunk ID: `{src.get('chunk_id')}`"
                                )

            mm_prompt = st.chat_input("Ask about the selected/uploaded device image or follow up...", key="mm_chat_in") or mm_clicked
            if mm_prompt:
                st.session_state.t2_messages.append({"role": "user", "content": mm_prompt})
                with st.spinner("Running VLM extraction, ambiguity check & RAG retrieval..."):
                    try:
                        files = None
                        if active_img_bytes and active_img_name:
                            files = {"file": (active_img_name, active_img_bytes, active_img_mime)}
                        data = {"conversation_id": st.session_state.t2_conv_id or "", "query": mm_prompt}
                        resp = httpx.post(f"{API_BASE}/chat/multimodal", data=data, files=files, timeout=180.0)
                        if resp.status_code == 200:
                            r_data = resp.json()
                            st.session_state.t2_messages.append({
                                "role": "assistant",
                                "content": r_data.get("answer", ""),
                                "sources": r_data.get("sources", []),
                                "image_desc": r_data.get("image_description"),
                                "clarification": r_data.get("clarification_needed", False),
                            })
                            st.rerun()
                        else:
                            st.error(f"Error {resp.status_code}: {resp.text}")
                    except Exception as e:
                        st.error(f"Multimodal request failed: {e}")

    # -------------------------------------------------------------- TAB 4: ARXIV RESEARCH EXPERT
    with tab_t4:
        CATS = ["cs.AI", "cs.CL", "cs.LG", "cs.CV", "cs.IR", "cs.NE"]
        f_c1, f_c2, f_c3, f_c4 = st.columns([1.2, 1.5, 1.3, 1.2])
        level = f_c1.selectbox("Explanation Depth", ["beginner", "intermediate", "expert"], index=1, key="ax_lvl")
        cats = f_c2.multiselect("Subfields", CATS, key="ax_cats")
        years = f_c3.slider("Publication Years", 2018, 2026, (2018, 2026), key="ax_yrs")
        author = f_c4.text_input("Author Filter", placeholder="e.g. Hinton", key="ax_auth")
        FILTERS = {"categories": cats or None, "year_from": years[0], "year_to": years[1], "author": author or None}

        def render_paper_card(p: dict, key_prefix: str, show_abstract: bool = False):
            concepts = "".join(f'<span class="pill">{c}</span>' for c in p.get("concepts", [])[:6])
            authors = ", ".join(p["authors"][:4]) + (" et al." if len(p["authors"]) > 4 else "")
            st.markdown(
                f'<div class="card"><b>{p["title"]}</b><br><small>{authors} · {p["year"]} · '
                f'{p["primary_category"]} ({p.get("category_name", "")}) · '
                f'<a href="{p["url"]}" target="_blank">arXiv:{p["id"]}</a> · Relevance {p.get("score", 0):.0%}'
                f'</small><br>{concepts}</div>',
                unsafe_allow_html=True,
            )
            if show_abstract:
                with st.expander("Read Full Abstract"):
                    st.write(p["abstract"])
            b1, b2 = st.columns(2)
            if b1.button("📝 Structured Summary", key=f"sum_{key_prefix}"):
                st.session_state.summary_target = p["id"]
            if b2.button("🔗 Find Similar Papers", key=f"sim_{key_prefix}"):
                st.session_state.similar_target = p["id"]

        ax_t_chat, ax_t_search, ax_t_overview, ax_t_viz = st.tabs([
            "💬 Research Chat & Follow-ups",
            "🔎 Paper Search & Summarizer",
            "📚 Multi-Paper Synthesis",
            "🕸️ Concept Graph & 2D Paper Map",
        ])

        with ax_t_chat:
            if "ax_session" not in st.session_state:
                st.session_state.ax_session = None
                st.session_state.ax_msgs = []
            for m in st.session_state.ax_msgs:
                with st.chat_message(m["role"], avatar="🧑" if m["role"] == "user" else "🔬"):
                    st.markdown(m["content"])
                    if m.get("meta"):
                        meta = m["meta"]
                        if meta["rewrite_method"] not in ("none", "reference"):
                            st.caption(f"🔁 Follow-up rewritten ({meta['rewrite_method']}): *{meta['standalone_query']}*")
                        st.caption(f"⏱️ {meta['latency_ms']} ms · Depth: {meta['level']}")
                        with st.expander(f"📄 Cited Research Papers ({len(meta['papers'])})"):
                            for p in meta["papers"]:
                                st.markdown(f"- [{p['title']}]({p['url']}) ({p['year']}) `arXiv:{p['id']}`")
            ax_q = st.chat_input(
                "Ask a research question (e.g. 'How does RAG reduce hallucinations?' or 'Summarize the first paper')",
                key="ax_chat_in",
            )
            if ax_q:
                with st.spinner("Searching 60,000 research papers & synthesizing explanation..."):
                    res = api(
                        "POST",
                        "/arxiv/chat",
                        json={"message": ax_q, "session_id": st.session_state.ax_session, "level": level, **FILTERS},
                    )
                if res:
                    st.session_state.ax_session = res["session_id"]
                    st.session_state.ax_msgs += [
                        {"role": "user", "content": ax_q},
                        {"role": "assistant", "content": res["answer"], "meta": res},
                    ]
                    st.rerun()

        with ax_t_search:
            sq_col1, sq_col2 = st.columns([4, 1])
            sq = sq_col1.text_input(
                "Search research papers",
                placeholder="vision transformers for medical image segmentation",
                key="ax_sq",
            )
            k_ax = sq_col2.slider("Max Results", 5, 25, 8, key="ax_k")
            if sq:
                res = api("POST", "/arxiv/search", json={"query": sq, "top_k": k_ax, **FILTERS})
                if res:
                    for i, p in enumerate(res["results"]):
                        render_paper_card(p, f"s_{i}", show_abstract=True)

            target = st.session_state.get("summary_target")
            if target:
                st.divider()
                with st.spinner(f"Extracting structured insights for arXiv:{target}…"):
                    s = api("GET", f"/arxiv/paper/{target}/summary", params={"level": level})
                if s:
                    st.subheader(f"📝 {s['paper']['title']}")
                    left, right = st.columns([3, 2])
                    with left:
                        if s["llm_summary"]:
                            st.markdown(s["llm_summary"])
                        st.markdown("**Extractive Summary (Centroid Sentences):**")
                        for sent in s["extractive_summary"]:
                            st.markdown(f"> {sent}")
                    with right:
                        st.markdown("**🔑 KeyBERT-MMR Keyphrases**")
                        st.markdown(
                            "".join(f'<span class="pill">{k} · {v:.2f}</span>' for k, v in s["keyphrases"]),
                            unsafe_allow_html=True,
                        )
                        ex = s["extracted"]
                        for lbl, key_ex in [
                            ("🎯 Contributions", "contributions"),
                            ("🧩 Models / Methods", "models_methods"),
                            ("🗂️ Datasets", "datasets"),
                            ("📏 Metrics", "metrics"),
                        ]:
                            if ex.get(key_ex):
                                st.markdown(f"**{lbl}:** " + "; ".join(ex[key_ex]))
                    if st.button("Close Summary", key="close_sum_btn"):
                        st.session_state.summary_target = None
                        st.rerun()

            sim = st.session_state.get("similar_target")
            if sim:
                st.divider()
                st.subheader(f"🔗 Papers Semantically Similar to arXiv:{sim}")
                res = api("GET", f"/arxiv/paper/{sim}/similar")
                if res:
                    for i, p in enumerate(res["results"]):
                        render_paper_card(p, f"sim_{i}")
                if st.button("Close Similar Papers", key="close_sim_btn"):
                    st.session_state.similar_target = None
                    st.rerun()

        with ax_t_overview:
            oq = st.text_input("Topic for multi-paper synthesis", placeholder="federated learning in healthcare", key="ax_oq")
            if st.button("Synthesize Literature Overview", disabled=not oq, key="ax_ov_btn"):
                with st.spinner("Synthesizing literature overview across top papers…"):
                    res = api("POST", "/arxiv/overview", json={"query": oq, "top_k": 5, "level": level, **FILTERS})
                if res and res.get("papers"):
                    st.markdown(res["overview"])
                    for i, p in enumerate(res["papers"]):
                        render_paper_card(p, f"ov_{i}")

        with ax_t_viz:
            vq = st.text_input("Research topic to visualize", value="transformers for medical imaging", key="ax_vq")
            which = st.radio("Visualization Mode", ["Concept Co-occurrence Graph", "2D Paper Cluster Map (t-SNE)", "Publication Trend"], horizontal=True)
            if which == "Concept Co-occurrence Graph" and vq:
                g = api("POST", "/arxiv/concepts/graph", json={"query": vq, "top_k": 40, **FILTERS})
                if g and g["nodes"]:
                    from pyvis.network import Network

                    net = Network(height="500px", width="100%", bgcolor="#f8fafc", font_color="#0f172a")
                    net.barnes_hut(gravity=-5500, spring_length=135)
                    mx = max(n["count"] for n in g["nodes"])
                    for nd in g["nodes"]:
                        net.add_node(
                            nd["id"],
                            label=nd["id"],
                            size=14 + 26 * nd["count"] / mx,
                            title=f"{nd['id']} ({nd['count']} papers)",
                            color="#0284c7" if nd["count"] > 1 else "#38bdf8",
                        )
                    for e in g["edges"]:
                        net.add_edge(
                            e["source"],
                            e["target"],
                            value=e["weight"],
                            color="#94a3b8" if e.get("semantic") else "#0369a1",
                            dashes=bool(e.get("semantic")),
                        )
                    components.html(net.generate_html(notebook=False), height=520)
            elif which == "2D Paper Cluster Map (t-SNE)" and vq:
                with st.spinner("Computing PCA + t-SNE 2D projection…"):
                    m = api("POST", "/arxiv/map", json={"query": vq, "top_k": 120, **FILTERS})
                if m and m["points"]:
                    df = pd.DataFrame(m["points"])
                    fig = px.scatter(
                        df,
                        x="x",
                        y="y",
                        color="category",
                        size=(150 - df["rank"]).clip(lower=10),
                        hover_data={"title": True, "year": True, "concepts": True, "x": False, "y": False},
                        template="plotly_white",
                        height=520,
                    )
                    fig.update_layout(xaxis_visible=False, yaxis_visible=False, legend_title="Category")
                    st.plotly_chart(fig, use_container_width=True)
            elif which == "Publication Trend":
                concept = st.text_input("Concept keyword", value="large language model", key="ax_trend_kw")
                if concept:
                    t = api("GET", "/arxiv/trend", params={"concept": concept})
                    if t:
                        df = pd.DataFrame({"Year": t["years"], "% of CS Papers": t["share_pct"], "Paper Count": t["counts"]})
                        fig = px.area(
                            df,
                            x="Year",
                            y="% of CS Papers",
                            hover_data=["Paper Count"],
                            template="plotly_white",
                            height=400,
                            color_discrete_sequence=["#0284c7"],
                        )
                        st.plotly_chart(fig, use_container_width=True)

    # -------------------------------------------------------------- TAB 5: SYSTEM DIAGNOSTICS
    with tab_sys:
        health = api("GET", "/health", timeout=5, silent=True)
        if health:
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("FastAPI Backend", health.get("status", "ok").upper(), "Port 8000 Online")
            m2.metric("PostgreSQL Store", health.get("database", "connected").capitalize(), "Single Source of Truth")
            m3.metric(
                "Local Ollama LLM",
                "Online" if health.get("ollama_available") else "Extractive Mode",
                health.get("embedding_model", "MiniLM-L6-v2").split("/")[-1],
            )
            m4.metric(
                "Indexed Vectors",
                f"{health.get('faiss_vectors', 0):,} KB Chunks",
                f"MedQuAD: {'Ready' if health.get('medical_index_ready') else 'Pending'} · arXiv: {'Ready' if health.get('arxiv_index_ready') else 'Pending'}",
            )
        else:
            st.warning("Backend health endpoint is unreachable. Ensure `zzrun.bat` or `run_all.bat` is running.")

    st.divider()


# ================================================================== HOSPITAL WEBSITE CONTENT
hero_b64 = get_asset_b64("hospital_hero.jpg")
cardio_b64 = get_asset_b64("dept_cardiology.jpg")
imaging_b64 = get_asset_b64("dept_imaging.jpg")
research_b64 = get_asset_b64("dept_research.jpg")

hero_left, hero_right = st.columns([1.25, 1])
with hero_left:
    st.markdown(
        """
    <div style="padding: 0.5rem 0.5rem 0.5rem 0;">
        <span class="pill" style="font-size: 0.82rem; padding: 4px 12px;">🏥 Accredited Tertiary Care & Research Teaching Hospital</span>
        <h1 style="color: #0f172a; font-size: 2.35rem; font-weight: 800; margin: 0.7rem 0 0.6rem 0; line-height: 1.2;">
            World-Class Clinical Care Powered by <span style="color: #0284c7;">Medical Intelligence</span>
        </h1>
        <p style="color: #475569; font-size: 1.02rem; line-height: 1.65; margin-bottom: 1.1rem;">
            St. Luke's Medical Center combines compassionate bedside medicine, advanced diagnostic radiology, 
            remote patient monitoring, and NIH-backed clinical decision support. Use our <b>Hospital AI Assistant</b> 
            at the bottom-right corner for instant symptom guidance, visiting policies, device support, and biomedical literature analysis.
        </p>
    </div>
    """,
        unsafe_allow_html=True,
    )
    btn_c1, btn_c2, _ = st.columns([1.2, 1.3, 1.5])
    if btn_c1.button("💬 Launch AI Assistant", type="primary", use_container_width=True):
        st.session_state.chat_open = True
        st.rerun()
    if btn_c2.button("📅 Patient Visiting Guide", use_container_width=True):
        st.session_state.chat_open = True
        st.rerun()

    st.markdown(
        """
    <div style="display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; margin-top: 1.2rem;">
        <div class="card" style="text-align: center; padding: 0.75rem;">
            <div style="font-size: 1.35rem; font-weight: 800; color: #0284c7;">450+</div>
            <div style="font-size: 0.76rem; color: #475569;">Specialist Doctors</div>
        </div>
        <div class="card" style="text-align: center; padding: 0.75rem;">
            <div style="font-size: 1.35rem; font-weight: 800; color: #0284c7;">16,400+</div>
            <div style="font-size: 0.76rem; color: #475569;">NIH Clinical Q&As</div>
        </div>
        <div class="card" style="text-align: center; padding: 0.75rem;">
            <div style="font-size: 1.35rem; font-weight: 800; color: #0284c7;">60,000+</div>
            <div style="font-size: 0.76rem; color: #475569;">Research Papers</div>
        </div>
        <div class="card" style="text-align: center; padding: 0.75rem;">
            <div style="font-size: 1.35rem; font-weight: 800; color: #0284c7;">24/7</div>
            <div style="font-size: 0.76rem; color: #475569;">Trauma & Triage</div>
        </div>
    </div>
    """,
        unsafe_allow_html=True,
    )

with hero_right:
    if hero_b64:
        st.markdown(
            f'<img src="{hero_b64}" style="width:100%; border-radius: 16px; border: 2px solid #dbeafe; '
            f'box-shadow: 0 12px 28px rgba(2, 132, 199, 0.14); object-fit: cover; max-height: 390px;">',
            unsafe_allow_html=True,
        )

st.markdown("<div style='height: 1.5rem;'></div>", unsafe_allow_html=True)

# ------------------------------------------------------------------ Clinical Centers of Excellence (With Medical Images)
st.markdown(
    """
<h2 style="color: #0f172a; font-size: 1.55rem; font-weight: 700; margin-bottom: 0.25rem;">
    🩺 Centers of Clinical Excellence & Research
</h2>
<p style="color: #64748b; font-size: 0.94rem; margin-bottom: 1rem;">
    Integrated multidisciplinary departments delivering evidence-based care, diagnostic imaging, and academic research.
</p>
""",
    unsafe_allow_html=True,
)

d1, d2, d3 = st.columns(3)
with d1:
    st.markdown(
        f"""
    <div class="dept-card">
        <img src="{cardio_b64}" alt="Cardiology & Remote Patient Monitoring">
        <div class="dept-body">
            <span class="pill">Heart & Vascular Institute</span>
            <h4>Cardiology & Remote Telemetry</h4>
            <p>
                24/7 ECG telemetry, heart failure management, hypertension clinics, and home monitoring with 
                hospital-issued <b>SmartWidget Pro</b> telemetry devices.
            </p>
        </div>
    </div>
    """,
        unsafe_allow_html=True,
    )

with d2:
    st.markdown(
        f"""
    <div class="dept-card">
        <img src="{imaging_b64}" alt="Diagnostic Imaging & Radiology">
        <div class="dept-body">
            <span class="pill">Diagnostic Radiology</span>
            <h4>3T MRI, CT & Visual Diagnostics</h4>
            <p>
                High-resolution neuroimaging, low-dose thoracic CT, ultrasound, and AI-assisted multimodal 
                inspection for medical devices and clinical documentation.
            </p>
        </div>
    </div>
    """,
        unsafe_allow_html=True,
    )

with d3:
    st.markdown(
        f"""
    <div class="dept-card">
        <img src="{research_b64}" alt="Biomedical & AI Clinical Research">
        <div class="dept-body">
            <span class="pill">Academic Research Wing</span>
            <h4>Biomedical & Computational Research</h4>
            <p>
                Translational research backed by 16,400+ NIH MedQuAD clinical protocols and 60,000+ peer-reviewed 
                computational and medical AI publications.
            </p>
        </div>
    </div>
    """,
        unsafe_allow_html=True,
    )

# ------------------------------------------------------------------ Patient Services & Hospital Information
st.markdown("<div style='height: 0.8rem;'></div>", unsafe_allow_html=True)
st.markdown(
    """
<h2 style="color: #0f172a; font-size: 1.45rem; font-weight: 700; margin-bottom: 0.75rem;">
    📋 Patient Information & Hospital Services
</h2>
""",
    unsafe_allow_html=True,
)

p1, p2, p3, p4 = st.columns(4)
with p1:
    st.markdown(
        """
    <div class="card" style="min-height: 155px;">
        <h4 style="margin:0 0 6px 0; color:#0369a1;">🕒 Visiting Hours</h4>
        <p style="font-size:0.86rem; color:#475569; margin:0;">
            <b>General Wards:</b> 10:00 AM – 8:00 PM daily (max 2 visitors).<br>
            <b>ICU / CCU:</b> 11:00 AM – 1:00 PM & 5:00 PM – 7:00 PM.
        </p>
    </div>
    """,
        unsafe_allow_html=True,
    )
with p2:
    st.markdown(
        """
    <div class="card" style="min-height: 155px;">
        <h4 style="margin:0 0 6px 0; color:#0369a1;">🧪 Lab & Scan Prep</h4>
        <p style="font-size:0.86rem; color:#475569; margin:0;">
            Arrive 30 minutes prior to MRI/CT appointments with photo ID. 
            6-hour fasting required for contrast CT and lipid panels.
        </p>
    </div>
    """,
        unsafe_allow_html=True,
    )
with p3:
    st.markdown(
        """
    <div class="card" style="min-height: 155px;">
        <h4 style="margin:0 0 6px 0; color:#0369a1;">📟 Device Support</h4>
        <p style="font-size:0.86rem; color:#475569; margin:0;">
            Discharged with a <b>SmartWidget Pro</b> monitor? Includes a 1-year hospital warranty and 
            24/7 troubleshooting via our AI Assistant.
        </p>
    </div>
    """,
        unsafe_allow_html=True,
    )
with p4:
    st.markdown(
        """
    <div class="card" style="min-height: 155px;">
        <h4 style="margin:0 0 6px 0; color:#0369a1;">🚑 Emergency Triage</h4>
        <p style="font-size:0.86rem; color:#475569; margin:0;">
            North Wing Gate 1. Immediate Level-1 resuscitation for chest pain, stroke, or acute respiratory distress.
        </p>
    </div>
    """,
        unsafe_allow_html=True,
    )

st.markdown(
    """
<div style="margin-top: 2rem; padding: 1.2rem; background: #eff6ff; border: 1px solid #bfdbfe; border-radius: 12px; display: flex; justify-content: space-between; align-items: center;">
    <div>
        <b style="color: #1e3a8a;">Need instant clinical answers, device troubleshooting, or research synthesis?</b><br>
        <span style="font-size: 0.88rem; color: #334155;">Click the floating <b>💬 Hospital AI Assistant</b> button at the bottom-right corner of your screen to access all AI capabilities.</span>
    </div>
    <span class="pill" style="background:#ffffff;">St. Luke's Digital Health Portal</span>
</div>
""",
    unsafe_allow_html=True,
)
