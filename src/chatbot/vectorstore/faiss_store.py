import os
import json
import logging
import numpy as np
import faiss
from typing import List, Tuple
from chatbot.config import settings

logger = logging.getLogger(__name__)

class FaissStore:
    def __init__(self):
        self.index_path = settings.faiss.index_path
        self.meta_path = f"{self.index_path}.meta.json"
        self.dimension = settings.faiss.dimension
        self.index = None
        self._load_or_create_index()

    def _load_or_create_index(self):
        if os.path.exists(self.index_path):
            try:
                self.index = faiss.read_index(self.index_path)
                logger.info(f"Loaded FAISS index with {self.index.ntotal} vectors from {self.index_path}")
            except Exception as e:
                logger.error(f"Failed to load FAISS index: {e}. Creating a new one.")
                self._create_new_index()
        else:
            self._create_new_index()

    def _create_new_index(self):
        base_index = faiss.IndexFlatIP(self.dimension)
        self.index = faiss.IndexIDMap(base_index)
        logger.info(f"Created new FAISS index with dimension {self.dimension}")

    def add_vectors(self, vectors: np.ndarray, ids: List[int]) -> None:
        """Add vectors with specific IDs to the index."""
        if len(vectors) == 0:
            return
            
        if len(vectors) != len(ids):
            raise ValueError(f"Number of vectors ({len(vectors)}) must match number of IDs ({len(ids)})")
            
        # Ensure vectors are float32 and contiguous
        vectors = np.ascontiguousarray(vectors, dtype=np.float32)
        if vectors.ndim == 1:
            vectors = vectors.reshape(1, -1)
        ids_array = np.array(ids, dtype=np.int64)
        
        self.index.add_with_ids(vectors, ids_array)
        logger.debug(f"Added {len(vectors)} vectors to FAISS. New total: {self.count}")

    def remove_vectors(self, ids: List[int]) -> int:
        """Remove vectors by their IDs. Returns number of vectors removed."""
        if not ids:
            return 0
            
        ids_array = np.array(ids, dtype=np.int64)
        removed_count = self.index.remove_ids(ids_array)
        logger.debug(f"Removed {removed_count} vectors from FAISS. New total: {self.index.ntotal}")
        return removed_count

    def search(self, query_vector: np.ndarray, top_k: int) -> List[Tuple[int, float]]:
        """Search the index. Returns list of (id, score)."""
        if self.index.ntotal == 0:
            return []
            
        query_vector = np.ascontiguousarray(np.expand_dims(query_vector, axis=0), dtype=np.float32)
        
        scores, ids = self.index.search(query_vector, top_k)
        
        results = []
        for i in range(len(ids[0])):
            doc_id = int(ids[0][i])
            score = float(scores[0][i])
            # FAISS returns -1 for ID if not enough results were found
            if doc_id >= 0:
                results.append((doc_id, score))
                
        return results

    @property
    def count(self) -> int:
        return self.index.ntotal if self.index is not None else 0

    def save(self) -> None:
        """Persist index and metadata to disk."""
        if self.index is None:
            return
        os.makedirs(os.path.dirname(self.index_path), exist_ok=True)
        faiss.write_index(self.index, self.index_path)
        
        meta = {
            "dimension": self.dimension,
            "ntotal": self.count,
            "embedding_model": settings.embeddings.model_name
        }
        with open(self.meta_path, 'w') as f:
            json.dump(meta, f)
            
        logger.info(f"Saved FAISS index ({self.count} vectors) to {self.index_path}")

    @property
    def total_vectors(self) -> int:
        return self.count


def verify_consistency(store: FaissStore, db_session) -> dict:
    """Compare active PostgreSQL chunks with vectors persisted in FAISS."""
    from chatbot.db.models import Chunk

    db_active_count = db_session.query(Chunk).filter(Chunk.status == "active").count()
    report = {
        "faiss_count": store.count,
        "db_active_count": db_active_count,
        "is_consistent": store.count == db_active_count,
    }
    if not report["is_consistent"]:
        logger.warning("FAISS/DB inconsistency: %s", report)
    return report

faiss_store = FaissStore()
