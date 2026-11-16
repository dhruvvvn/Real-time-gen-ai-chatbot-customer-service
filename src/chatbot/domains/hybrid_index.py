"""Hybrid (dense + keyword) retrieval index used by the Medical and arXiv bots.

Folder layout produced by `HybridIndex.build(...)`::

    <folder>/
        manifest.json        - model name, counts, build time
        records.jsonl        - one JSON record per document (text + metadata)
        dense.faiss          - FAISS inner-product index over normalised embeddings
        embeddings.npy       - same vectors as float16 (used for the 2-D paper map)
        bm25_weights.npz     - pre-computed BM25 matrix
        bm25_vectorizer.pkl  - vocabulary

Search = FAISS top-N  +  BM25 top-N  ->  Reciprocal Rank Fusion  ->  (optional) cross-encoder re-rank.
"""
import json
import logging
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

import faiss
import numpy as np

from chatbot.config import settings
from chatbot.domains.bm25 import BM25

logger = logging.getLogger(__name__)

RRF_K = 60  # standard constant from Cormack et al. (2009)


@dataclass
class Hit:
    idx: int
    record: dict
    dense_score: float = 0.0
    bm25_score: float = 0.0
    rrf_score: float = 0.0
    rerank_score: Optional[float] = None
    dense_rank: Optional[int] = None
    bm25_rank: Optional[int] = None
    extra: dict = field(default_factory=dict)

    @property
    def confidence(self) -> float:
        """0..1 relevance estimate: cross-encoder probability if available, else cosine."""
        if self.rerank_score is not None:
            return float(1.0 / (1.0 + np.exp(-self.rerank_score)))
        return max(0.0, min(1.0, self.dense_score))


class HybridIndex:
    def __init__(self, folder: str | Path):
        self.folder = Path(folder)
        self.records: list[dict] = []
        self.index: Optional[faiss.Index] = None
        self.bm25: Optional[BM25] = None
        self.manifest: dict = {}
        self._embeddings: Optional[np.ndarray] = None

    # ------------------------------------------------------------------ build
    @classmethod
    def build(cls, folder: str | Path, records: list[dict], text_fn: Callable[[dict], str],
              embed_text_fn: Optional[Callable[[dict], str]] = None, batch_size: int = 128,
              extra_manifest: Optional[dict] = None) -> "HybridIndex":
        """Embed + index `records`. `text_fn` gives the text for BM25,
        `embed_text_fn` (defaults to text_fn) the text for the dense encoder."""
        from chatbot.embeddings.encoder import encoder

        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        embed_text_fn = embed_text_fn or text_fn
        t0 = time.time()

        texts = [embed_text_fn(r) for r in records]
        vectors = np.zeros((len(texts), settings.faiss.dimension), dtype=np.float32)
        for start in range(0, len(texts), batch_size):
            vectors[start:start + batch_size] = encoder.encode(texts[start:start + batch_size])
            done = min(start + batch_size, len(texts))
            if (start // batch_size) % 20 == 0 or done == len(texts):
                rate = done / max(time.time() - t0, 1e-6)
                logger.info("Embedded %d/%d (%.0f docs/s)", done, len(texts), rate)
                print(f"  embedded {done}/{len(texts)}  ({rate:.0f} docs/s)", flush=True)

        index = faiss.IndexFlatIP(vectors.shape[1])
        index.add(vectors)
        faiss.write_index(index, str(folder / "dense.faiss"))
        np.save(folder / "embeddings.npy", vectors.astype(np.float16))

        bm25 = BM25().fit([text_fn(r) for r in records])
        bm25.save(folder)

        with open(folder / "records.jsonl", "w", encoding="utf-8") as f:
            for r in records:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

        vec = bm25.vectorizer
        vocab_len = len(vec.vocabulary_) if vec is not None and hasattr(vec, "vocabulary_") else 0
        manifest = {
            "count": len(records),
            "embedding_model": settings.embeddings.model_name,
            "dimension": vectors.shape[1],
            "bm25_vocab": vocab_len,
            "built_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "build_seconds": round(time.time() - t0, 1),
            **(extra_manifest or {}),
        }
        (folder / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        logger.info("Built hybrid index at %s: %s", folder, manifest)
        return cls(folder).load()

    # ------------------------------------------------------------------- load
    @property
    def exists(self) -> bool:
        return (self.folder / "manifest.json").exists()

    def load(self) -> "HybridIndex":
        if not self.exists:
            raise FileNotFoundError(
                f"Index not built: {self.folder}. Run the matching scripts/build_*_index.py first."
            )
        self.manifest = json.loads((self.folder / "manifest.json").read_text(encoding="utf-8"))
        if self.manifest.get("embedding_model") != settings.embeddings.model_name:
            logger.warning("Index %s was built with %s but config uses %s - rebuild recommended.",
                           self.folder, self.manifest.get("embedding_model"), settings.embeddings.model_name)
        with open(self.folder / "records.jsonl", encoding="utf-8") as f:
            self.records = [json.loads(line) for line in f]
        self.index = faiss.read_index(str(self.folder / "dense.faiss"))
        self.bm25 = BM25.load(self.folder)
        logger.info("Loaded %s (%d records)", self.folder.name, len(self.records))
        return self

    @property
    def embeddings(self) -> np.ndarray:
        if self._embeddings is None:
            self._embeddings = np.load(self.folder / "embeddings.npy").astype(np.float32)
        return self._embeddings

    def __len__(self) -> int:
        return len(self.records)

    # ----------------------------------------------------------------- search
    def dense_search(self, query_vec: np.ndarray, k: int,
                     allowed: Optional[np.ndarray] = None) -> list[tuple[int, float]]:
        if self.index is None:
            raise RuntimeError(f"Index is not loaded for {self.folder}")
        index = self.index
        q = np.ascontiguousarray(query_vec.reshape(1, -1), dtype=np.float32)
        params = None
        if allowed is not None:
            ids = np.flatnonzero(allowed).astype(np.int64)
            if len(ids) == 0:
                return []
            # Pre-filtering inside FAISS: only the allowed rows are scored.
            params = faiss.SearchParameters()
            params.sel = faiss.IDSelectorBatch(ids)
            k = min(k, len(ids))
        scores, ids = index.search(q, k, params=params) if params else index.search(q, k)
        return [(int(i), float(s)) for i, s in zip(ids[0], scores[0]) if i >= 0]

    def bm25_search(self, query: str, k: int,
                    allowed: Optional[np.ndarray] = None) -> list[tuple[int, float]]:
        if self.bm25 is None:
            raise RuntimeError(f"BM25 is not loaded for {self.folder}")
        bm25 = self.bm25
        scores = bm25.scores(query)
        if allowed is not None:
            scores = np.where(allowed, scores, 0.0)
        k = min(k, len(scores))
        if k == 0:
            return []
        top = np.argpartition(-scores, k - 1)[:k]
        top = top[np.argsort(-scores[top])]
        return [(int(i), float(scores[i])) for i in top if scores[i] > 0]

    def search(self, query: str, top_k: int = 5, candidates: int = 50,
               allowed: Optional[np.ndarray] = None, rerank: bool = True,
               rerank_text_fn: Optional[Callable[[dict], str]] = None,
               boost_fn: Optional[Callable[[Hit], float]] = None) -> list[Hit]:
        """Hybrid search. `allowed` = boolean mask over records (metadata filter).
        `boost_fn(hit)` may return a multiplicative boost applied to the fused score."""
        from chatbot.embeddings.encoder import encoder

        if self.index is None or self.bm25 is None:
            raise RuntimeError(f"HybridIndex at {self.folder} is not loaded. Call .load() first.")
        index = self.index
        if not query.strip():
            return []
        qvec = encoder.encode(query)
        dense = self.dense_search(qvec, candidates, allowed)
        sparse_hits = self.bm25_search(query, candidates, allowed)

        hits: dict[int, Hit] = {}
        for rank, (i, s) in enumerate(dense):
            h = hits.setdefault(i, Hit(idx=i, record=self.records[i]))
            h.dense_score, h.dense_rank = s, rank + 1
            h.rrf_score += 1.0 / (RRF_K + rank + 1)
        for rank, (i, s) in enumerate(sparse_hits):
            h = hits.setdefault(i, Hit(idx=i, record=self.records[i]))
            h.bm25_score, h.bm25_rank = s, rank + 1
            h.rrf_score += 1.0 / (RRF_K + rank + 1)

        # Dense score is needed for confidence even when the doc came only from BM25.
        missing = [h for h in hits.values() if h.dense_rank is None]
        if missing:
            vecs = np.vstack([index.reconstruct(h.idx) for h in missing])
            for h, s in zip(missing, vecs @ qvec):
                h.dense_score = float(s)

        if boost_fn:
            for h in hits.values():
                h.rrf_score *= boost_fn(h)

        ranked = sorted(hits.values(), key=lambda h: h.rrf_score, reverse=True)
        if rerank and ranked:
            from chatbot.domains.reranker import reranker
            pool = ranked[: max(top_k * 4, 20)]
            ranked = reranker.rerank(query, pool, rerank_text_fn or (lambda r: r.get("text", ""))) or ranked
            if boost_fn and ranked and ranked[0].rerank_score is not None:
                # keep intent/metadata boosts meaningful after re-ranking
                ranked.sort(key=lambda h: (h.rerank_score or 0) + np.log(max(boost_fn(h), 1e-6)) * 2,
                            reverse=True)
        return ranked[:top_k]

    def mask(self, predicate: Callable[[dict], bool]) -> np.ndarray:
        return np.fromiter((predicate(r) for r in self.records), dtype=bool, count=len(self.records))
