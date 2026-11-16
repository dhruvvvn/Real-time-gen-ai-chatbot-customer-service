import os
import sys

import streamlit as st

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import api, highlight_entities, legend, setup  # noqa: E402

setup("Medical Q&A Assistant", "Task 3 · 16k expert-written NIH answers (MedQuAD) · hybrid retrieval · medical NER",
      "🩺", "#0ea5e9", "#7c3aed")

QTYPES = ["(any)", "information", "symptoms", "treatment", "causes", "exams and tests", "prevention", "outlook",
          "inheritance", "genetic changes", "frequency", "susceptibility", "complications", "stages", "research",
          "considerations"]
SOURCES = {"(any)": None, "NIH Genetic & Rare Diseases (GARD)": "GARD", "Genetics Home Reference": "GHR",
           "National Cancer Institute": "CancerGov", "MedlinePlus": "MPlusHealthTopics", "NIDDK": "NIDDK",
           "NINDS": "NINDS", "NIHSeniorHealth": "NIHSeniorHealth", "NHLBI": "NHLBI", "CDC": "CDC"}
EXAMPLES = ["What are the symptoms of glaucoma?", "How is type 2 diabetes treated?",
            "Is Huntington disease inherited?", "What causes high blood pressure?",
            "I have a headache and fever, what could cause this?", "How to diagnose Parkinson's disease?"]

with st.sidebar:
    st.header("⚙️ Settings")
    mode = st.radio("Answer mode", ["extractive", "generative"],
                    help="Extractive = exact NIH answer (no hallucination). Generative = LLM (Mistral) "
                         "summarises the top 3 answers with citations.")
    top_k = st.slider("Sources to retrieve", 1, 10, 5)
    qtype = st.selectbox("Question type filter", QTYPES)
    source = st.selectbox("Source filter", list(SOURCES))
    show_debug = st.toggle("Show retrieval internals", value=False)
    if st.button("🗑️ Clear chat"):
        st.session_state.med_msgs = []
        st.rerun()
    stats = api("GET", "/medical/stats", timeout=60)
    if stats:
        st.caption(f"📚 {stats['qa_pairs']:,} QA pairs · {stats['topics']:,} topics · "
                   f"{stats['ner_terms']:,} NER terms")

st.markdown(f"**Entity legend:** {legend()}", unsafe_allow_html=True)

if "med_msgs" not in st.session_state:
    st.session_state.med_msgs = []

cols = st.columns(3)
clicked = None
for i, ex in enumerate(EXAMPLES):
    if cols[i % 3].button(ex, key=f"ex{i}", use_container_width=True):
        clicked = ex


def render(res: dict, show_debug: bool):
    if res["mode"] == "emergency":
        st.error(res["answer"])
        return
    m = [f'<span class="metric">🎯 Intent: <b>{res["intent_label"]}</b> ({res["intent_confidence"]:.0%})</span>',
         f'<span class="metric">📈 Confidence: <b>{res["confidence"]:.0%}</b></span>',
         f'<span class="metric">🧠 Mode: <b>{res["mode"]}</b></span>',
         f'<span class="metric">⏱️ {res["latency_ms"]} ms</span>']
    st.markdown(f'<div class="metric-row">{"".join(m)}</div>', unsafe_allow_html=True)
    if res["mode"] == "no_answer":
        st.warning(res["answer"])
    else:
        st.markdown(res["answer"])
    groups = {k: v for k, v in res["entity_groups"].items() if v}
    if groups:
        st.markdown("**Detected medical entities:** " + " · ".join(f"**{k.title()}**: {', '.join(v)}"
                                                                  for k, v in groups.items()))
    if res["sources"]:
        with st.expander(f"📑 Sources ({len(res['sources'])})", expanded=False):
            for i, s in enumerate(res["sources"], 1):
                st.markdown(
                    f'<div class="card"><b>[{i}] {s["question"]}</b><br>'
                    f'<span class="pill">{s["qtype"]}</span><span class="pill">{s["source_name"]}</span>'
                    f'<span class="pill">confidence {s["confidence"]:.0%}</span><br>'
                    f'<small>{s["answer_preview"][:300]}…</small><br>'
                    f'<a href="{s["url"]}" target="_blank">{s["url"]}</a></div>', unsafe_allow_html=True)
                if show_debug:
                    st.caption(f"dense cos={s['dense_score']} (rank {s['dense_rank']}) · "
                               f"BM25={s['bm25_score']} (rank {s['bm25_rank']})")
    if res.get("related_questions"):
        st.markdown("**Related questions:** " + " · ".join(f"_{q}_" for q in res["related_questions"]))
    st.markdown(f'<div class="disclaimer">⚕️ {res["disclaimer"]}</div>', unsafe_allow_html=True)


for msg in st.session_state.med_msgs:
    with st.chat_message(msg["role"], avatar="🧑" if msg["role"] == "user" else "🩺"):
        if msg["role"] == "user":
            st.markdown(highlight_entities(msg["content"], msg.get("entities", [])), unsafe_allow_html=True)
        else:
            render(msg["res"], show_debug)

prompt = st.chat_input("Ask a medical question (e.g. 'What are the treatments for asthma?')") or clicked
if prompt:
    with st.spinner("Searching NIH knowledge base…"):
        res = api("POST", "/medical/ask", json={
            "question": prompt, "mode": mode, "top_k": top_k,
            "qtype_filter": None if qtype == "(any)" else qtype, "source_filter": SOURCES[source]})
    if res:
        st.session_state.med_msgs.append({"role": "user", "content": prompt, "entities": res["entities"]})
        st.session_state.med_msgs.append({"role": "assistant", "res": res})
        st.rerun()
