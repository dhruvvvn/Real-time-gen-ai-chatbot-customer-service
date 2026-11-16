from dataclasses import dataclass, field
from typing import List, Dict, Any
from chatbot.db.engine import get_session
from chatbot.db.models import Chunk, Document, Source
from chatbot.embeddings.encoder import encoder
from chatbot.vectorstore.faiss_store import faiss_store
from chatbot.config import settings

@dataclass
class RetrievalResult:
    chunk_id: int
    content: str
    score: float
    document_title: str
    source_name: str
    metadata: Dict[str, Any] = field(default_factory=dict)

class Retriever:
    def __init__(self):
        self.top_k = settings.retrieval.top_k
        self.threshold = settings.retrieval.relevance_threshold

    def retrieve(self, query: str, top_k: int = None, source_filter: str = None) -> List[RetrievalResult]:
        if not query.strip():
            return []

        query_vector = encoder.encode(query)
        search_results = faiss_store.search(query_vector, top_k or self.top_k)

        # Filter by threshold
        valid_results = [(c_id, score) for c_id, score in search_results if score >= self.threshold]
        if not valid_results:
            return []

        chunk_ids = [c_id for c_id, _ in valid_results]
        score_map = {c_id: score for c_id, score in valid_results}

        db = next(get_session())
        try:
            chunks = (
                db.query(Chunk, Document, Source)
                .join(Document, Chunk.document_id == Document.id)
                .join(Source, Document.source_id == Source.id)
                .filter(Chunk.id.in_(chunk_ids), Chunk.status == 'active')
                .filter(Source.name == source_filter if source_filter else True)
                .all()
            )

            results = []
            for chunk, doc, source in chunks:
                results.append(RetrievalResult(
                    chunk_id=chunk.id,
                    content=chunk.content,
                    score=score_map[chunk.id],
                    document_title=doc.title or doc.source_identifier,
                    source_name=source.name,
                    metadata=chunk.metadata_json or {}
                ))
                
            # Sort by score descending (as DB fetch might not preserve order)
            results.sort(key=lambda x: x.score, reverse=True)
            return results
        except Exception:
            return []
        finally:
            db.close()
