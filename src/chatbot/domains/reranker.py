"""Cross-encoder re-ranker.

A bi-encoder (FAISS) embeds query and document separately - fast but coarse.
A cross-encoder reads (query, document) *together* and scores relevance much
more precisely, so we use it only on the top ~20 fused candidates.
Falls back silently (returns None) if the model is not available offline.
"""
import logging
import os
from typing import Callable, Optional

logger = logging.getLogger(__name__)

RERANKER_MODEL = os.getenv("RERANKER_MODEL", "cross-encoder/ms-marco-MiniLM-L-6-v2")


class Reranker:
    def __init__(self, model_name: str = RERANKER_MODEL):
        self.model_name = model_name
        self._model = None
        self._failed = False

    @property
    def available(self) -> bool:
        return self._load() is not None

    def _load(self):
        if self._model is None and not self._failed:
            try:
                from sentence_transformers import CrossEncoder
                self._model = CrossEncoder(self.model_name, max_length=384)
                logger.info("Loaded re-ranker %s", self.model_name)
            except Exception as e:  # offline / not downloaded
                logger.warning("Re-ranker unavailable (%s) - using fused ranking only.", e)
                self._failed = True
        return self._model

    def rerank(self, query: str, hits: list, text_fn: Callable[[dict], str]) -> Optional[list]:
        model = self._load()
        if model is None or not hits:
            return None
        try:
            scores = model.predict([(query, text_fn(h.record)[:2000]) for h in hits], show_progress_bar=False)
            for h, s in zip(hits, scores):
                h.rerank_score = float(s)
            return sorted(hits, key=lambda h: h.rerank_score, reverse=True)
        except Exception as e:
            logger.warning("Re-ranking failed (%s) - falling back to fused hits", e)
            return hits


reranker = Reranker()
