import os
import sys

import pandas as pd
import plotly.express as px
import streamlit as st
import streamlit.components.v1 as components

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import api, setup  # noqa: E402

setup("arXiv CS Research Expert", "Task 4 · 60k Computer-Science papers · search · summaries · explanations · "
      "follow-ups · concept maps", "🎓", "#7c3aed", "#db2777")

CATS = ["cs.AI", "cs.CL", "cs.LG", "cs.CV", "cs.IR", "cs.NE"]

with st.sidebar:
    st.header("⚙️ Settings")
    level = st.select_slider("Explanation level", ["beginner", "intermediate", "expert"], value="intermediate")
    cats = st.multiselect("Categories", CATS, help="cs.AI AI · cs.CL NLP · cs.LG ML · cs.CV Vision · "
                                                   "cs.IR Retrieval · cs.NE Neural/Evolutionary")
    years = st.slider("Year range", 2018, 2026, (2018, 2026))
    author = st.text_input("Author contains")
    stats = api("GET", "/arxiv/stats", timeout=60)
    if stats:
        st.caption(f"📚 {stats['papers']:,} papers indexed · LLM: "
                   f"{'🟢 ' + stats['llm_model'] if stats['llm_available'] else '🔴 offline (extractive mode)'}")

FILTERS = {"categories": cats or None, "year_from": years[0], "year_to": years[1], "author": author or None}


def paper_card(p: dict, key: str, show_abstract: bool = False):
    concepts = "".join(f'<span class="pill">{c}</span>' for c in p.get("concepts", [])[:6])
    authors = ", ".join(p["authors"][:4]) + (" et al." if len(p["authors"]) > 4 else "")
    st.markdown(f'<div class="card"><b>{p["title"]}</b><br><small>{authors} · {p["year"]} · '
                f'{p["primary_category"]} ({p.get("category_name", "")}) · '
                f'<a href="{p["url"]}" target="_blank">arXiv:{p["id"]}</a> · relevance {p.get("score", 0):.0%}'
                f'</small><br>{concepts}</div>', unsafe_allow_html=True)
    if show_abstract:
        with st.expander("Abstract"):
            st.write(p["abstract"])
    c1, c2 = st.columns(2)
    if c1.button("📝 Summarize", key=f"sum-{key}"):
        st.session_state.summary_target = p["id"]
    if c2.button("🔗 Similar papers", key=f"sim-{key}"):
        st.session_state.similar_target = p["id"]


tab_chat, tab_search, tab_overview, tab_viz = st.tabs(
    ["💬 Expert Chat", "🔎 Paper Search", "📚 Topic Overview", "🕸️ Concept Visualization"])

# ------------------------------------------------------------------ chat
with tab_chat:
    if "ax_session" not in st.session_state:
        st.session_state.ax_session = None
        st.session_state.ax_msgs = []
    top = st.columns([4, 1])
    top[0].caption("Ask anything about CS research. Follow-ups like *'how does it compare to RNNs?'* or "
                   "*'summarize the second paper'* use the conversation context.")
    if top[1].button("🆕 New chat"):
        st.session_state.ax_session, st.session_state.ax_msgs = None, []
        st.rerun()
    for m in st.session_state.ax_msgs:
        with st.chat_message(m["role"], avatar="🧑" if m["role"] == "user" else "🎓"):
            st.markdown(m["content"])
            if m.get("meta"):
                meta = m["meta"]
                if meta["rewrite_method"] not in ("none", "reference"):
                    st.caption(f"🔁 Follow-up rewritten ({meta['rewrite_method']}): *{meta['standalone_query']}*")
                st.caption(f"⏱️ {meta['latency_ms']} ms · level: {meta['level']}")
                with st.expander(f"📄 Papers used ({len(meta['papers'])})"):
                    for p in meta["papers"]:
                        st.markdown(f"- [{p['title']}]({p['url']}) ({p['year']}) `arXiv:{p['id']}`")
    if q := st.chat_input("e.g. What is retrieval-augmented generation?"):
        with st.spinner("Searching papers and thinking…"):
            res = api("POST", "/arxiv/chat", json={"message": q, "session_id": st.session_state.ax_session,
                                                   "level": level, **FILTERS})
        if res:
            st.session_state.ax_session = res["session_id"]
            st.session_state.ax_msgs += [{"role": "user", "content": q},
                                         {"role": "assistant", "content": res["answer"], "meta": res}]
            st.rerun()

# ---------------------------------------------------------------- search
with tab_search:
    sq = st.text_input("Search papers", placeholder="contrastive learning for medical images", key="sq")
    k = st.slider("Results", 5, 30, 10)
    if sq:
        res = api("POST", "/arxiv/search", json={"query": sq, "top_k": k, **FILTERS})
        if res:
            st.caption(f"{len(res['results'])} results (hybrid BM25 + embeddings, cross-encoder re-ranked)")
            for i, p in enumerate(res["results"]):
                paper_card(p, f"s{i}", show_abstract=True)

    target = st.session_state.get("summary_target")
    if target:
        st.divider()
        with st.spinner(f"Summarizing arXiv:{target}…"):
            s = api("GET", f"/arxiv/paper/{target}/summary", params={"level": level})
        if s:
            st.subheader(f"📝 {s['paper']['title']}")
            left, right = st.columns([3, 2])
            with left:
                if s["llm_summary"]:
                    st.markdown(s["llm_summary"])
                st.markdown("**Extractive summary (key sentences):**")
                for sent in s["extractive_summary"]:
                    st.markdown(f"> {sent}")
            with right:
                st.markdown("**🔑 Keyphrases (KeyBERT-MMR)**")
                st.markdown("".join(f'<span class="pill">{k} · {v:.2f}</span>' for k, v in s["keyphrases"]),
                            unsafe_allow_html=True)
                ex = s["extracted"]
                for label, key in [("🎯 Contributions", "contributions"), ("🧩 Models / methods", "models_methods"),
                                   ("🗂️ Datasets", "datasets"), ("📏 Metrics", "metrics")]:
                    if ex.get(key):
                        st.markdown(f"**{label}:** " + "; ".join(ex[key]))
            if st.button("Close summary"):
                st.session_state.summary_target = None
                st.rerun()

    sim = st.session_state.get("similar_target")
    if sim:
        st.divider()
        st.subheader(f"🔗 Papers similar to arXiv:{sim}")
        res = api("GET", f"/arxiv/paper/{sim}/similar")
        if res:
            for i, p in enumerate(res["results"]):
                paper_card(p, f"sim{i}")
        if st.button("Close similar"):
            st.session_state.similar_target = None
            st.rerun()

# -------------------------------------------------------------- overview
with tab_overview:
    oq = st.text_input("Research topic", placeholder="graph neural networks for drug discovery", key="oq")
    n = st.slider("Papers to synthesise", 2, 8, 5)
    if st.button("Generate literature overview", disabled=not oq):
        with st.spinner("Reading abstracts and writing an overview…"):
            res = api("POST", "/arxiv/overview", json={"query": oq, "top_k": n, "level": level, **FILTERS})
        if res and res["papers"]:
            st.markdown(res["overview"])
            st.caption(f"Mode: {res['mode']}")
            for i, p in enumerate(res["papers"]):
                paper_card(p, f"o{i}")

# ----------------------------------------------------------------- viz
with tab_viz:
    vq = st.text_input("Topic to visualise", value="transformers for computer vision", key="vq")
    which = st.radio("Visualization", ["Concept graph", "Paper map (t-SNE)", "Concept trend"], horizontal=True)
    if which == "Concept graph" and vq:
        g = api("POST", "/arxiv/concepts/graph", json={"query": vq, "top_k": 40, **FILTERS})
        if g and g["nodes"]:
            from pyvis.network import Network
            net = Network(height="560px", width="100%", bgcolor="#f8fafc", font_color="#0f172a")
            net.barnes_hut(gravity=-6000, spring_length=140)
            mx = max(n["count"] for n in g["nodes"])
            for nd in g["nodes"]:
                net.add_node(nd["id"], label=nd["id"], size=12 + 28 * nd["count"] / mx,
                             title=f"{nd['id']} · in {nd['count']} papers · e.g. arXiv:{', '.join(nd['papers'][:3])}",
                             color="#0284c7" if nd["count"] > 1 else "#38bdf8")
            for e in g["edges"]:
                net.add_edge(e["source"], e["target"], value=e["weight"],
                             color="#94a3b8" if e.get("semantic") else "#0369a1", dashes=bool(e.get("semantic")))
            components.html(net.generate_html(notebook=False), height=580)
            st.caption("Node size = how many of the top-40 papers mention the concept. Solid edge = concepts "
                       "co-occur in the same paper; dashed = semantically similar (embedding cosine).")
    elif which == "Paper map (t-SNE)" and vq:
        with st.spinner("Projecting embeddings…"):
            m = api("POST", "/arxiv/map", json={"query": vq, "top_k": 150, **FILTERS})
        if m and m["points"]:
            df = pd.DataFrame(m["points"])
            fig = px.scatter(df, x="x", y="y", color="category", size=(160 - df["rank"]).clip(lower=10),
                             hover_data={"title": True, "year": True, "concepts": True, "x": False, "y": False},
                             template="plotly_white", height=600)
            fig.update_layout(xaxis_visible=False, yaxis_visible=False, legend_title="Category")
            st.plotly_chart(fig, use_container_width=True)
            st.caption("Each dot is a paper; nearby dots have similar abstracts (t-SNE of 384-d sentence "
                       "embeddings). Bigger dot = more relevant to the query.")
    elif which == "Concept trend":
        concept = st.text_input("Concept", value="large language model")
        if concept:
            t = api("GET", "/arxiv/trend", params={"concept": concept})
            if t:
                df = pd.DataFrame({"year": t["years"], "% of papers": t["share_pct"], "papers": t["counts"]})
                fig = px.area(df, x="year", y="% of papers", hover_data=["papers"], template="plotly_white",
                              height=420, title=f"Share of indexed CS papers mentioning “{concept}”",
                              color_discrete_sequence=["#0284c7"])
                st.plotly_chart(fig, use_container_width=True)
