from fastapi import APIRouter, BackgroundTasks, HTTPException
from api.schemas import (
    IngestionRunResponse,
    IngestionStatusResponse,
    SourceResponse,
    TriggerRequest,
    TriggerResponse,
)
from chatbot.db.engine import get_session
from chatbot.db.models import Source, IngestionRun, Document, Chunk
from chatbot.ingestion.pipeline import IngestionPipeline

router = APIRouter()

def run_ingestion_task(source_id: int):
    pipeline = IngestionPipeline(source_id)
    pipeline.run()

@router.post("/{source_id}/trigger", response_model=IngestionRunResponse)
def trigger_ingestion(source_id: int, background_tasks: BackgroundTasks):
    db = next(get_session())
    try:
        source = db.query(Source).filter(Source.id == source_id, Source.enabled == True).first()
        if not source:
            raise HTTPException(status_code=404, detail="Source not found or disabled")
            
        background_tasks.add_task(run_ingestion_task, source_id)
        
        return IngestionRunResponse(
            run_id=-1, # Will be created in background
            source_id=source_id,
            status="accepted",
            message=f"Ingestion started in background for source '{source.name}'"
        )
    finally:
        db.close()

@router.post("/trigger", response_model=TriggerResponse)
def trigger_all(request: TriggerRequest, background_tasks: BackgroundTasks):
    db = next(get_session())
    try:
        query = db.query(Source).filter(Source.enabled == True)
        if request.source_name:
            query = query.filter(Source.name == request.source_name)
        sources = query.all()
        if request.source_name and not sources:
            raise HTTPException(status_code=404, detail="Source not found or disabled")
        for source in sources:
            background_tasks.add_task(run_ingestion_task, source.id)
        names = ", ".join(source.name for source in sources) or "no sources"
        return TriggerResponse(run_ids=[-1] * len(sources), message=f"Ingestion started for: {names}")
    finally:
        db.close()

@router.get("/status", response_model=IngestionStatusResponse)
def ingestion_status(limit: int = 10):
    db = next(get_session())
    try:
        runs = db.query(IngestionRun).order_by(IngestionRun.id.desc()).limit(max(1, min(limit, 100))).all()
        return IngestionStatusResponse(runs=[{
            "id": run.id,
            "source_id": run.source_id,
            "status": run.status,
            "started_at": run.started_at.isoformat() if run.started_at else None,
            "completed_at": run.completed_at.isoformat() if run.completed_at else None,
            "docs_found": run.docs_found,
            "docs_new": run.docs_new,
            "docs_modified": run.docs_modified,
            "docs_deleted": run.docs_deleted,
            "docs_unchanged": run.docs_unchanged,
            "docs_failed": run.docs_failed,
        } for run in runs])
    except Exception:
        return IngestionStatusResponse(runs=[])
    finally:
        db.close()

@router.get("/runs/{run_id}")
def ingestion_run(run_id: int):
    db = next(get_session())
    try:
        run = db.query(IngestionRun).filter(IngestionRun.id == run_id).first()
        if not run:
            raise HTTPException(status_code=404, detail="Ingestion run not found")
        return {
            "id": run.id, "source_id": run.source_id, "status": run.status,
            "started_at": run.started_at, "completed_at": run.completed_at,
            "docs_found": run.docs_found, "docs_new": run.docs_new,
            "docs_modified": run.docs_modified, "docs_deleted": run.docs_deleted,
            "docs_unchanged": run.docs_unchanged, "docs_failed": run.docs_failed,
            "chunks_created": run.chunks_created, "chunks_removed": run.chunks_removed,
            "error_message": run.error_message,
            "logs": [{"id": log.id, "action": log.action, "source_identifier": log.source_identifier}
                     for log in run.logs],
        }
    finally:
        db.close()

@router.get("/sources", response_model=list[SourceResponse])
def sources():
    db = next(get_session())
    try:
        return [SourceResponse(
            id=source.id, name=source.name, type=source.source_type,
            enabled=source.enabled,
            document_count=db.query(Document).filter(Document.source_id == source.id, Document.status == "active").count(),
            chunk_count=db.query(Chunk).join(Document).filter(Document.source_id == source.id, Chunk.status == "active").count(),
        ) for source in db.query(Source).all()]
    except Exception:
        return []
    finally:
        db.close()
