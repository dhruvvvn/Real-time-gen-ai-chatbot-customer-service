"""Task 4 orchestration: search, summarise, explain, follow-ups, visualisations.

Conversation flow for /chat:
    user msg -> resolve references ("the second paper") -> rewrite follow-up into a
    standalone query (LLM, heuristic fallback) -> hybrid search over arXiv-CS ->
    grounded explanation at the chosen level with [arXiv:id] citations ->
    store turn + "papers in focus" in the session.
"""
import json
import logging
import re
import threading
import time
import uuid
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Optional

import numpy as np

from chatbot.arxiv.dataset import CATEGORY_NAMES
from chatbot.arxiv.extraction import centroid_summary, extract_info, keybert_keyphrases
from chatbot.domains.hybrid_index import Hit, HybridIndex
from chatbot.domains.llm import llm
from chatbot.domains.paths import ARXIV_INDEX_DIR

logger = logging.getLogger(__name__)

LEVELS = {
    "beginner": "Explain like to a first-year undergraduate: intuition first, an everyday analogy, no heavy math.",
    "intermediate": "Explain to a CS student who knows basic ML: key mechanism, main equations in words, trade-offs.",
    "expert": "Explain to a researcher: precise technical detail, assumptions, how it compares to alternatives, "
              "open problems.",
}
EXPERT_SYSTEM = (
    "You are an expert computer-science research assistant. Ground your answer in the numbered arXiv abstracts "
    "provided and cite them inline as [arXiv:ID]. You may add well-known textbook background, but never invent "
    "paper titles, results or numbers that are not in the abstracts. If the abstracts are not relevant, say so "
    "and answer briefly from general knowledge, clearly marked as such."
)
ORDINALS = {"first": 0, "1st": 0, "second": 1, "2nd": 1, "third": 2, "3rd": 2, "fourth": 3, "4th": 3,
            "fifth": 4, "5th": 4, "last": -1}
FOLLOWUP_HINT = re.compile(r"\b(it|its|this|that|these|those|they|them|the paper|the method|above|previous|"
                           r"compare|difference|why|how about|what about|more|elaborate|example)\b", re.I)


def record_text(r: dict) -> str:
    return f"{r['title']} {r['title']} {r['abstract']} {' '.join(r.get('concepts', []))}"


def embed_text(r: dict) -> str:
    return f"{r['title']}. {r['abstract']}"


def rerank_text(r: dict) -> str:
    return f"{r['title']}. {r['abstract'][:1000]}"


@dataclass
class Session:
    id: str
    history: list[dict] = field(default_factory=list)       # {"role", "content"}
    focus_papers: list[str] = field(default_factory=list)   # arXiv ids from the last answer
    created: float = field(default_factory=time.time)


class ArxivExpert:
    def __init__(self, index_dir=ARXIV_INDEX_DIR):
        self.index = HybridIndex(index_dir)
        self.id_to_idx: dict[str, int] = {}
        self.sessions: dict[str, Session] = {}
        self.summary_cache: dict[tuple, dict] = {}
        self._lock = threading.Lock()
        self._concept_df: Optional[Counter] = None
        self._text_lower: Optional[list[str]] = None

    @property
    def ready(self) -> bool:
        return bool(self.index.records)

    def load(self) -> "ArxivExpert":
        with self._lock:
            if not self.ready:
                self.index.load()
                self.id_to_idx = {r["id"]: i for i, r in enumerate(self.index.records)}
        return self

    # ------------------------------------------------------------ stats
    def stats(self) -> dict:
        self.load()
        recs = self.index.records
        return {
            "papers": len(recs),
            "by_category": {f"{c} - {CATEGORY_NAMES.get(c, c)}": n
                            for c, n in Counter(r["primary_category"] for r in recs).most_common()},
            "by_year": dict(sorted(Counter(r["year"] for r in recs).items())),
            "manifest": {k: v for k, v in self.index.manifest.items() if k != "global_map"},
            "llm_available": llm.available(),
            "llm_model": llm.model,
        }

    # ----------------------------------------------------------- search
    def _mask(self, categories: Optional[list[str]], year_from: Optional[int], year_to: Optional[int],
              author: Optional[str]):
        if not (categories or year_from or year_to or author):
            return None
        cats = set(categories or [])
        a = (author or "").lower()
        return self.index.mask(lambda r: (not cats or bool(cats & set(r["categories"])))
                               and (not year_from or r["year"] >= year_from)
                               and (not year_to or r["year"] <= year_to)
                               and (not a or any(a in x.lower() for x in r["authors"])))

    def search(self, query: str, top_k: int = 10, categories=None, year_from=None, year_to=None,
               author=None, rerank: bool = True) -> list[dict]:
        self.load()
        hits = self.index.search(query, top_k=top_k, allowed=self._mask(categories, year_from, year_to, author),
                                 rerank=rerank, rerank_text_fn=rerank_text, candidates=80)
        return [self._paper(h) for h in hits]

    def paper(self, arxiv_id: str) -> Optional[dict]:
        self.load()
        i = self.id_to_idx.get(arxiv_id)
        return None if i is None else self._paper(Hit(idx=i, record=self.index.records[i]))

    def similar(self, arxiv_id: str, top_k: int = 5) -> list[dict]:
        self.load()
        i = self.id_to_idx.get(arxiv_id)
        if i is None:
            return []
        vec = self.index.index.reconstruct(i)
        res = self.index.dense_search(vec, top_k + 1)
        return [self._paper(Hit(idx=j, record=self.index.records[j], dense_score=s)) for j, s in res if j != i][:top_k]

    @staticmethod
    def _paper(h: Hit) -> dict:
        r = h.record
        primary_cat = r.get("primary_category", "")
        return {
            "id": r.get("id", ""),
            "title": r.get("title", ""),
            "abstract": r.get("abstract", ""),
            "authors": r.get("authors", []),
            "categories": r.get("categories", []),
            "primary_category": primary_cat,
            "year": r.get("year", 0),
            "url": r.get("url", f"https://arxiv.org/abs/{r.get('id', '')}"),
            "concepts": r.get("concepts", []),
            "category_name": CATEGORY_NAMES.get(primary_cat, primary_cat),
            "score": round(h.confidence, 3),
            "dense_rank": h.dense_rank,
            "bm25_rank": h.bm25_rank,
        }

    # -------------------------------------------------------- summaries
    def summarize(self, arxiv_id: str, level: str = "intermediate") -> Optional[dict]:
        p = self.paper(arxiv_id)
        if not p:
            return None
        key = (arxiv_id, level)
        if key in self.summary_cache:
            return {**self.summary_cache[key], "cached": True}
        info = extract_info(p["title"], p["abstract"])
        keyphrases = keybert_keyphrases(f"{p['title']}. {p['abstract']}", top_n=8)
        extractive = centroid_summary(p["abstract"], 3)
        prompt = (
            f"Title: {p['title']}\nAbstract: {p['abstract']}\n\n"
            f"Audience: {LEVELS.get(level, LEVELS['intermediate'])}\n"
            "Write a structured summary in Markdown with exactly these headings:\n"
            "**TL;DR** (one sentence)\n**Problem**\n**Method**\n**Key results**\n**Why it matters**\n"
            "**Limitations / open questions** (infer cautiously; say 'not stated' if unknown)\n"
            "Use only information from the abstract."
        )
        llm_summary = llm.generate(prompt, system="You summarise research papers faithfully and concisely.",
                                   max_tokens=450)
        summary_text = llm_summary or (" ".join(extractive) if extractive else p.get("abstract", ""))
        kp_strings = [k[0] if isinstance(k, (list, tuple)) else str(k) for k in keyphrases]
        out = {"paper": p, "level": level, "llm_summary": llm_summary,
               "summary": summary_text,
               "summary_mode": "generative" if llm_summary else "extractive",
               "extractive_summary": extractive, "keyphrases": keyphrases,
               "keyphrases_mmr": kp_strings, "extracted": info, "cached": False}
        self.summary_cache[key] = out
        return out

    def topic_overview(self, query: str, top_k: int = 5, level: str = "intermediate", **filters) -> dict:
        """Multi-document summary: retrieve top papers, then synthesise (map-reduce collapsed into one
        prompt because abstracts are short)."""
        papers = self.search(query, top_k=top_k, **filters)
        if not papers:
            return {"query": query, "overview": None, "papers": []}
        ctx = "\n\n".join(f"[arXiv:{p['id']}] {p['title']} ({p['year']})\n{p['abstract'][:1200]}" for p in papers)
        prompt = (f"Research topic: {query}\n\nAbstracts:\n{ctx}\n\n"
                  f"{LEVELS.get(level, LEVELS['intermediate'])}\n"
                  "Write a short literature overview: main approaches, how they differ, common datasets/results, "
                  "and open challenges. Cite as [arXiv:ID].")
        overview = llm.generate(prompt, system=EXPERT_SYSTEM, max_tokens=550, num_ctx=6144)
        if not overview:
            overview = "\n".join(f"- **{p['title']}** ({p['year']}) [arXiv:{p['id']}]: "
                                 f"{' '.join(centroid_summary(p['abstract'], 1))}" for p in papers)
        return {"query": query, "overview": overview, "papers": papers,
                "mode": "generative" if llm.available() else "extractive"}

    # ------------------------------------------------------------- chat
    def new_session(self) -> str:
        sid = uuid.uuid4().hex[:12]
        self.sessions[sid] = Session(sid)
        if len(self.sessions) > 500:                                # simple LRU-ish cap
            oldest = sorted(self.sessions.values(), key=lambda s: s.created)[:100]
            for s in oldest:
                self.sessions.pop(s.id, None)
        return sid

    def _resolve_reference(self, msg: str, session: Session) -> Optional[str]:
        if not session.focus_papers:
            return None
        m = re.search(r"\b(first|1st|second|2nd|third|3rd|fourth|4th|fifth|5th|last)\b\s+(paper|one|article|result)",
                      msg, re.I)
        if m:
            idx = ORDINALS[m.group(1).lower()]
            if -len(session.focus_papers) <= idx < len(session.focus_papers):
                return session.focus_papers[idx]
        m = re.search(r"\b(\d{4}\.\d{4,5})\b", msg)
        if m and m.group(1) in self.id_to_idx:
            return m.group(1)
        return None

    def rewrite_query(self, msg: str, session: Session) -> tuple[str, str]:
        """Return (standalone_query, method)."""
        user_turns = [h["content"] for h in session.history if h["role"] == "user"]
        if not user_turns or not FOLLOWUP_HINT.search(msg):
            return msg, "none"
        hist = "\n".join(f"{h['role']}: {h['content'][:300]}" for h in session.history[-4:])
        prompt = (f"Conversation:\n{hist}\n\nFollow-up question: {msg}\n\n"
                  "Rewrite the follow-up as ONE standalone search query that contains the specific topic names "
                  "from the conversation. Output only the query, nothing else.")
        rewritten = llm.generate(prompt, system="You rewrite follow-up questions into standalone search queries.",
                                 max_tokens=40, temperature=0.0)
        if rewritten:
            rewritten = rewritten.strip().strip('"').split("\n")[0][:200]
            if len(rewritten) > 3:
                return rewritten, "llm"
        prev_topic = user_turns[-1][:150].strip() if user_turns else ""
        return f"{prev_topic} {msg}".strip(), "heuristic"   # fallback: carry previous topic forward

    def chat(self, message: str, session_id: Optional[str] = None, level: str = "intermediate",
             top_k: int = 4, **filters) -> dict:
        t0 = time.time()
        self.load()
        if not session_id or session_id not in self.sessions:
            session_id = self.new_session()
        session = self.sessions[session_id]

        ref_id = self._resolve_reference(message, session)
        if ref_id and re.search(r"summar|tl;?dr|overview|explain|about", message, re.I):
            s = self.summarize(ref_id, level)
            answer = s["llm_summary"] or ("**Summary (extractive):**\n" + " ".join(s["extractive_summary"]))
            answer = f"**{s['paper']['title']}** [arXiv:{ref_id}]\n\n{answer}"
            papers, standalone, method = [s["paper"]], message, "reference"
        else:
            standalone, method = self.rewrite_query(message, session)
            papers = self.search(standalone, top_k=top_k, **filters)
            mask = self._mask(filters.get("categories"), filters.get("year_from"), filters.get("year_to"), filters.get("author"))
            matching_count = int(mask.sum()) if mask is not None else len(self.index.records)
            cat_str = ", ".join(filters.get("categories") or ["all CS categories"])
            yr_str = f"{filters.get('year_from') or 2018}–{filters.get('year_to') or 2026}"
            stats_ctx = (
                f"Indexed corpus statistics: {len(self.index.records):,} total CS papers in index; "
                f"{matching_count:,} papers match current active filter (categories: {cat_str}, years: {yr_str})."
            )
            answer = self._explain(message, standalone, papers, session, level, stats_ctx=stats_ctx)
            session.focus_papers = [p["id"] for p in papers]

        session.history += [{"role": "user", "content": message}, {"role": "assistant", "content": answer}]
        session.history = session.history[-12:]
        return {"session_id": session_id, "answer": answer, "papers": papers, "standalone_query": standalone,
                "rewritten_query": standalone, "rewrite_method": method, "level": level,
                "llm_used": llm.available(), "latency_ms": int((time.time() - t0) * 1000)}

    def _explain(self, msg: str, standalone: str, papers: list[dict], session: Session, level: str,
                 stats_ctx: str = "") -> str:
        ctx = "\n\n".join(f"[arXiv:{p['id']}] {p['title']} ({p['year']})\n{p['abstract'][:900]}" for p in papers) \
            or "(no relevant abstracts found)"
        hist = "\n".join(f"{h['role']}: {h['content'][:300]}" for h in session.history[-4:]) or "(none)"
        prompt = (f"{stats_ctx}\n\nRecent conversation:\n{hist}\n\nRelevant arXiv abstracts:\n{ctx}\n\n"
                  f"Audience: {LEVELS.get(level, LEVELS['intermediate'])}\n\n"
                  f"Question: {msg}\n(Standalone form: {standalone})\n\nAnswer:")
        out = llm.generate(prompt, system=EXPERT_SYSTEM, max_tokens=320, num_ctx=3072)
        if out:
            return out
        # Extractive fallback when no LLM: key sentences from the top papers.
        if not papers:
            return "I couldn't find relevant papers for that question in the arXiv-CS subset."
        lines = [f"*{stats_ctx}*\n\n*Showing key findings extracted from the most relevant papers:*\n"]
        for p in papers[:3]:
            lines.append(f"- **{p['title']}** ({p['year']}) [arXiv:{p['id']}]: "
                         f"{' '.join(centroid_summary(p['abstract'], 2))}")
        return "\n".join(lines)

    # --------------------------------------------------- visualisation
    def concept_graph(self, query: str, top_k: int = 40, max_nodes: int = 35, **filters) -> dict:
        """Nodes = concepts of the top papers, edge weight = #papers where two concepts co-occur."""
        papers = self.search(query, top_k=top_k, rerank=False, **filters)
        freq, co, concept_papers = Counter(), Counter(), defaultdict(list)
        for p in papers:
            cs = list(dict.fromkeys(p["concepts"][:6]))
            freq.update(cs)
            for c in cs:
                concept_papers[c].append(p["id"])
            for i in range(len(cs)):
                for j in range(i + 1, len(cs)):
                    co[tuple(sorted((cs[i], cs[j])))] += 1
        nodes = [c for c, _ in freq.most_common(max_nodes)]
        keep = set(nodes)
        edges = [{"source": a, "target": b, "weight": w} for (a, b), w in co.items() if a in keep and b in keep]
        # If co-occurrence is sparse, connect concepts by embedding similarity so the graph is readable.
        if nodes and len(edges) < len(nodes):
            from chatbot.embeddings.encoder import encoder
            vecs = encoder.encode(nodes)
            sim = vecs @ vecs.T
            for i in range(len(nodes)):
                for j in np.argsort(-sim[i])[1:3]:
                    if sim[i, j] > 0.45:
                        edges.append({"source": nodes[i], "target": nodes[int(j)], "weight": 0.5, "semantic": True})
        return {"query": query,
                "nodes": [{"id": c, "count": freq[c], "papers": concept_papers[c][:5]} for c in nodes],
                "edges": edges, "papers": papers}

    def paper_map(self, query: str, top_k: int = 150, **filters) -> dict:
        """2-D projection (PCA -> t-SNE) of the embeddings of the top papers: clusters = sub-topics."""
        from sklearn.decomposition import PCA
        from sklearn.manifold import TSNE

        self.load()
        hits = self.index.search(query, top_k=top_k, candidates=max(top_k, 200), rerank=False,
                                 allowed=self._mask(filters.get("categories"), filters.get("year_from"),
                                                    filters.get("year_to"), filters.get("author")))
        if len(hits) < 5:
            return {"query": query, "points": []}
        vecs = self.index.embeddings[[h.idx for h in hits]]
        reduced = PCA(n_components=min(30, len(hits) - 1), random_state=0).fit_transform(vecs)
        xy = TSNE(n_components=2, perplexity=min(30, len(hits) // 4), random_state=0, init="pca").fit_transform(reduced)
        return {"query": query, "points": [
            {"x": float(x), "y": float(y), "id": h.record["id"], "title": h.record["title"],
             "year": h.record["year"], "category": h.record["primary_category"],
             "primary_category": h.record["primary_category"], "rank": r + 1,
             "concepts": ", ".join(h.record.get("concepts", [])[:3])}
            for r, (h, (x, y)) in enumerate(zip(hits, xy))]}

    def concept_trend(self, concept: str, categories: Optional[list[str]] = None) -> dict:
        """Papers per year whose title/abstract mention the concept (normalised by papers that year)."""
        self.load()
        if self._text_lower is None:
            self._text_lower = [f"{r['title']} {r['abstract']}".lower() for r in self.index.records]
        c = concept.lower().strip()
        totals, hits = Counter(), Counter()
        cats = set(categories or [])
        for r, t in zip(self.index.records, self._text_lower):
            if cats and not cats & set(r["categories"]):
                continue
            totals[r["year"]] += 1
            if c in t:
                hits[r["year"]] += 1
        years = sorted(totals)
        return {"concept": concept, "years": years, "counts": [hits[y] for y in years],
                "share_pct": [round(100 * hits[y] / totals[y], 2) if totals[y] else 0 for y in years]}


arxiv_expert = ArxivExpert()
