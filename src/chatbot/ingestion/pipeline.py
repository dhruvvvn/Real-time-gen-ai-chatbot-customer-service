import logging
from datetime import datetime
from typing import Dict, Any, List
from sqlalchemy import text
from chatbot.db.engine import get_session
from chatbot.db.models import Source, Document, Chunk, IngestionRun, IngestionLog
from chatbot.ingestion.sources.local_files import get_source_instance
from chatbot.ingestion.cleaner import TextCleaner
from chatbot.ingestion.chunker import TextChunker
from chatbot.embeddings.encoder import encoder
from chatbot.vectorstore.faiss_store import faiss_store
from chatbot.utils.hashing import calculate_sha256
from chatbot.config import settings

logger = logging.getLogger(__name__)

class IngestionPipeline:
    def __init__(self, source_id: int):
        self.source_id = source_id
        self.chunker = TextChunker()

    def run(self):
        db = next(get_session())
        
        is_postgres = False
        try:
            is_postgres = bool(db.bind and db.bind.dialect.name == "postgresql")
        except Exception:
            pass

        lock_id = 100000 + self.source_id
        if is_postgres:
            result = db.execute(text(f"SELECT pg_try_advisory_lock({lock_id})")).scalar()
            if not result:
                logger.warning(f"Ingestion for source {self.source_id} is already running.")
                db.close()
                return

        run_record = None
        try:
            source = db.query(Source).filter(Source.id == self.source_id, Source.enabled == True).first()
            if not source:
                logger.error(f"Source {self.source_id} not found or disabled.")
                return

            run_record = IngestionRun(source_id=self.source_id, status='running')
            db.add(run_record)
            db.commit()

            logger.info(f"Starting ingestion for source: {source.name}")
            source_impl = get_source_instance(source.source_type, source.config)
            scanned_items = source_impl.scan()
            run_record.docs_found = len(scanned_items)

            # Get active documents from DB
            active_docs = db.query(Document).filter(
                Document.source_id == self.source_id, 
                Document.status == 'active'
            ).all()
            
            db_doc_map = {doc.source_identifier: doc for doc in active_docs}
            scanned_map = {item.identifier: item for item in scanned_items}

            new_ids = set(scanned_map.keys()) - set(db_doc_map.keys())
            existing_ids = set(scanned_map.keys()).intersection(set(db_doc_map.keys()))
            deleted_ids = set(db_doc_map.keys()) - set(scanned_map.keys())

            # 1. Process NEW items
            for ident in new_ids:
                try:
                    item = scanned_map[ident]
                    content_hash = calculate_sha256(item.content)
                    
                    doc = Document(
                        source_id=self.source_id,
                        source_identifier=ident,
                        title=item.metadata.get("filename", ident),
                        content_hash=content_hash,
                        raw_content=item.content,
                        status='active',
                        version=1,
                        mime_type=item.mime_type,
                        file_size_bytes=len(item.content.encode('utf-8'))
                    )
                    db.add(doc)
                    db.flush() # get doc.id

                    run_record.chunks_created += self._process_document_chunks(db, doc, item.content)

                    log = IngestionLog(run_id=run_record.id, document_id=doc.id, action='created', source_identifier=ident, new_content_hash=content_hash)
                    db.add(log)
                    run_record.docs_new += 1
                except Exception as e:
                    logger.error(f"Failed to process new item {ident}: {e}")
                    run_record.docs_failed += 1

            # 2. Process EXISTING items
            for ident in existing_ids:
                try:
                    item = scanned_map[ident]
                    old_doc = db_doc_map[ident]
                    new_hash = calculate_sha256(item.content)

                    if new_hash == old_doc.content_hash:
                        log = IngestionLog(run_id=run_record.id, document_id=old_doc.id, action='skipped', source_identifier=ident)
                        db.add(log)
                        run_record.docs_unchanged += 1
                        continue

                    # Item changed
                    old_doc.status = 'superseded'
                    old_doc.updated_at = datetime.utcnow()
                    
                    # Remove old chunks
                    old_chunks = db.query(Chunk).filter(Chunk.document_id == old_doc.id).all()
                    old_chunk_ids = [c.id for c in old_chunks]
                    if old_chunk_ids:
                        run_record.chunks_removed += faiss_store.remove_vectors(old_chunk_ids)
                        for c in old_chunks:
                            c.status = 'inactive'
                    
                    # Create new document version
                    new_doc = Document(
                        source_id=self.source_id,
                        source_identifier=ident,
                        title=item.metadata.get("filename", ident),
                        content_hash=new_hash,
                        raw_content=item.content,
                        status='active',
                        version=old_doc.version + 1,
                        mime_type=item.mime_type,
                        file_size_bytes=len(item.content.encode('utf-8'))
                    )
                    db.add(new_doc)
                    db.flush()

                    run_record.chunks_created += self._process_document_chunks(db, new_doc, item.content)

                    log = IngestionLog(
                        run_id=run_record.id, document_id=new_doc.id, action='updated', 
                        source_identifier=ident, old_content_hash=old_doc.content_hash, new_content_hash=new_hash
                    )
                    db.add(log)
                    run_record.docs_modified += 1
                except Exception as e:
                    logger.error(f"Failed to process existing item {ident}: {e}")
                    run_record.docs_failed += 1

            # 3. Process DELETED items
            for ident in deleted_ids:
                try:
                    old_doc = db_doc_map[ident]
                    old_doc.status = 'deleted'
                    old_doc.deleted_at = datetime.utcnow()

                    old_chunks = db.query(Chunk).filter(Chunk.document_id == old_doc.id).all()
                    old_chunk_ids = [c.id for c in old_chunks]
                    if old_chunk_ids:
                        run_record.chunks_removed += faiss_store.remove_vectors(old_chunk_ids)
                        for c in old_chunks:
                            c.status = 'inactive'

                    log = IngestionLog(run_id=run_record.id, document_id=old_doc.id, action='deleted', source_identifier=ident)
                    db.add(log)
                    run_record.docs_deleted += 1
                except Exception as e:
                    logger.error(f"Failed to process deleted item {ident}: {e}")
                    run_record.docs_failed += 1

            # Persist FAISS and DB
            faiss_store.save()
            run_record.status = 'completed'
            run_record.completed_at = datetime.utcnow()
            db.commit()
            logger.info(f"Ingestion completed for source {source.name}")

        except Exception as e:
            logger.exception("Ingestion failed")
            if run_record:
                try:
                    db.rollback()
                    failed_run = db.query(IngestionRun).filter(IngestionRun.id == run_record.id).first()
                    if failed_run:
                        failed_run.status = 'failed'
                        failed_run.error_message = str(e)
                        failed_run.completed_at = datetime.utcnow()
                        db.commit()
                except Exception as rollback_err:
                    logger.error(f"Failed to record run failure: {rollback_err}")
        finally:
            if is_postgres:
                try:
                    db.execute(text(f"SELECT pg_advisory_unlock({lock_id})"))
                except Exception:
                    pass
            db.close()

    def _process_document_chunks(self, db, doc: Document, raw_content: str):
        cleaned_text = TextCleaner.clean(raw_content)
        chunk_datas = self.chunker.chunk(cleaned_text)
        
        chunks = []
        for cd in chunk_datas:
            c = Chunk(
                document_id=doc.id,
                chunk_index=cd.index,
                content=cd.content,
                content_hash=calculate_sha256(cd.content),
                embedding_model=settings.embeddings.model_name,
                char_count=cd.char_count,
                status='active'
            )
            db.add(c)
            chunks.append(c)
            
        db.flush() # assign ids to chunks
        
        # Encode and add to FAISS
        if chunks:
            texts_to_encode = [c.content for c in chunks]
            ids_to_add = [c.id for c in chunks]
            vectors = encoder.encode(texts_to_encode)
            faiss_store.add_vectors(vectors, ids_to_add)

        return len(chunks)
