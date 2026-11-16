"""Okapi BM25 keyword search, vectorised with scikit-learn + scipy.

The full BM25 weight of every (document, term) pair is pre-computed once at
build time, so a query is just one sparse matrix-vector product.

    score(d, q) = sum_t  idf(t) * tf(t,d) * (k1 + 1) / (tf(t,d) + k1 * (1 - b + b * |d| / avgdl))
"""
import pickle
from pathlib import Path
from typing import Optional

import numpy as np
from scipy import sparse
from sklearn.feature_extraction.text import CountVectorizer


class BM25:
    def __init__(self, k1: float = 1.5, b: float = 0.75):
        self.k1 = k1
        self.b = b
        self.vectorizer: Optional[CountVectorizer] = None
        self.weights: Optional[sparse.csr_matrix] = None  # docs x terms

    def fit(self, texts: list[str]) -> "BM25":
        self.vectorizer = CountVectorizer(
            lowercase=True,
            stop_words="english",
            token_pattern=r"(?u)\b[a-zA-Z0-9][a-zA-Z0-9\-]*[a-zA-Z0-9]\b|\b[a-zA-Z0-9]\b",
            dtype=np.float32,
        )
        tf = self.vectorizer.fit_transform(texts).tocsr().astype(np.float32)
        n_docs = tf.shape[0]
        doc_len = np.asarray(tf.sum(axis=1)).ravel()
        avgdl = float(doc_len.mean()) if n_docs else 1.0

        df = np.bincount(tf.indices, minlength=tf.shape[1]).astype(np.float32)
        idf = np.log(1.0 + (n_docs - df + 0.5) / (df + 0.5)).astype(np.float32)

        # Apply the BM25 saturation formula to every non-zero entry in place.
        rows = np.repeat(np.arange(n_docs), np.diff(tf.indptr))
        norm = self.k1 * (1.0 - self.b + self.b * doc_len[rows] / avgdl)
        data = tf.data
        tf.data = idf[tf.indices] * data * (self.k1 + 1.0) / (data + norm)
        self.weights = tf
        return self

    def scores(self, query: str) -> np.ndarray:
        if self.vectorizer is None or self.weights is None:
            raise RuntimeError("BM25 index not fitted or loaded")
        if not query or not query.strip():
            return np.zeros(self.weights.shape[0], dtype=np.float32)
        q = self.vectorizer.transform([query])
        if q.nnz == 0:
            return np.zeros(self.weights.shape[0], dtype=np.float32)
        q.data[:] = 1.0  # each query term counts once
        return np.asarray((self.weights @ q.T).toarray()).ravel()

    def query_terms(self, query: str) -> list[str]:
        if self.vectorizer is None:
            return []
        analyzer = self.vectorizer.build_analyzer()
        vocab = self.vectorizer.vocabulary_
        return [t for t in analyzer(query) if t in vocab]

    def save(self, folder: str | Path) -> None:
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        sparse.save_npz(folder / "bm25_weights.npz", self.weights)
        with open(folder / "bm25_vectorizer.pkl", "wb") as f:
            pickle.dump({"vectorizer": self.vectorizer, "k1": self.k1, "b": self.b}, f)

    @classmethod
    def load(cls, folder: str | Path) -> "BM25":
        folder = Path(folder)
        with open(folder / "bm25_vectorizer.pkl", "rb") as f:
            state = pickle.load(f)
        obj = cls(state["k1"], state["b"])
        obj.vectorizer = state["vectorizer"]
        obj.weights = sparse.load_npz(folder / "bm25_weights.npz").tocsr()
        return obj
