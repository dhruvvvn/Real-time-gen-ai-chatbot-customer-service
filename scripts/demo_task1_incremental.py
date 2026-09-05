"""Run the Task 1 create/unchanged/update/delete acceptance checks."""

import argparse
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "src"))

from chatbot.db.engine import SessionLocal
from chatbot.db.models import Chunk, Document, Source
from chatbot.ingestion.pipeline import IngestionPipeline
from chatbot.vectorstore.faiss_store import FaissStore, faiss_store, verify_consistency
from chatbot.generation.generator import ResponseGenerator


V1 = """The DemoWidget warranty lasts twelve months from purchase. Support can replace a defective unit after validating the order number and purchase date."""
V2 = """The DemoWidget warranty lasts twenty-four months from purchase. Support can replace a defective unit after validating the order number and purchase date."""


def run(source_id: int) -> None:
    db = SessionLocal()
    source = db.query(Source).filter(Source.id == source_id).first()
    if not source or source.source_type != "local_directory":
        raise RuntimeError(f"Local source {source_id} was not found")
    path = Path(source.config["path"]) / "incremental_demo.md"
    backup = path.read_bytes() if path.exists() else None
    def ingest():
        IngestionPipeline(source_id).run()

    def active_document():
        db.expire_all()
        return db.query(Document).filter(
            Document.source_id == source_id,
            Document.source_identifier == path.name,
            Document.status == "active",
        ).one_or_none()

    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(V1, encoding="utf-8")
        ingest()
        first = active_document()
        assert first and first.version == 1
        first_chunks = {c.id for c in db.query(Chunk).filter(Chunk.document_id == first.id).all()}
        assert first_chunks and faiss_store.total_vectors >= len(first_chunks)
        assert verify_consistency(faiss_store, db)["is_consistent"]

        ingest()
        unchanged = active_document()
        assert unchanged.id == first.id and unchanged.version == 1
        assert verify_consistency(faiss_store, db)["is_consistent"]

        path.write_text(V2, encoding="utf-8")
        ingest()
        updated = active_document()
        assert updated and updated.id != first.id and updated.version == 2
        assert all(c.status == "inactive" for c in db.query(Chunk).filter(Chunk.id.in_(first_chunks)).all())
        updated_chunks = {c.id for c in db.query(Chunk).filter(Chunk.document_id == updated.id).all()}
        assert updated_chunks and faiss_store.total_vectors >= len(updated_chunks)
        assert verify_consistency(faiss_store, db)["is_consistent"]

        path.unlink()
        ingest()
        db.expire_all()
        deleted = db.query(Document).filter(Document.id == updated.id).one()
        assert deleted.status == "deleted"
        assert all(c.status == "inactive" for c in db.query(Chunk).filter(Chunk.id.in_(updated_chunks)).all())
        assert verify_consistency(faiss_store, db)["is_consistent"]
        vectors_after_delete = faiss_store.total_vectors

        # H: an unavailable source fails without changing the existing index.
        db.expire_all()
        source.config = {**source.config, "path": str(path.parent / "does-not-exist")}
        db.commit()
        ingest()
        db.expire_all()
        failed = db.query(Document).filter(Document.source_id == source_id).count()
        assert failed >= 1 and faiss_store.count == vectors_after_delete
        assert verify_consistency(faiss_store, db)["is_consistent"]
        source.config = {**source.config, "path": str(path.parent)}
        db.commit()

        # F/G: grounded generation works and the persisted index reloads.
        response = ResponseGenerator().generate("What is the SmartWidget Pro warranty period?")
        assert response.sources and response.answer.strip()
        reloaded = FaissStore()
        assert reloaded.count == vectors_after_delete
        print("Task 1 incremental checks: PASS")
    finally:
        if backup is None:
            path.unlink(missing_ok=True)
        else:
            path.write_bytes(backup)
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source_id", nargs="?", type=int, default=1)
    run(parser.parse_args().source_id)
