import uuid
from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from starlette.concurrency import run_in_threadpool

from api.schemas import ConversationHistoryResponse, ConversationResponse, MessageResponse, MultimodalResponse
from chatbot.config import settings
from chatbot.memory.manager import MemoryManager
from chatbot.multimodal.router import MultimodalRouter, RouterRequest


router = APIRouter()
memory = MemoryManager()
multimodal = MultimodalRouter(memory=memory)


@router.post("/conversations", response_model=ConversationResponse)
def create_conversation():
    return ConversationResponse(conversation_id=memory.create_conversation())


@router.get("/conversations/{conversation_id}", response_model=ConversationHistoryResponse)
def conversation_history(conversation_id: str):
    try:
        messages = memory.get_history(conversation_id, limit=100)
    except Exception as exc:
        raise HTTPException(status_code=404, detail="Conversation not found") from exc
    return ConversationHistoryResponse(
        conversation_id=conversation_id,
        messages=[MessageResponse(
            role=m.role, content=m.content, image_path=m.image_path,
            image_description=m.image_description, retrieved_chunk_ids=m.retrieved_chunk_ids
        ) for m in messages],
    )


@router.post("/chat/multimodal", response_model=MultimodalResponse)
async def multimodal_chat(
    conversation_id: str = Form("default-multimodal-session"),
    query: str = Form(""),
    file: UploadFile | None = File(None),
):
    conversation_id = (conversation_id or "").strip() or "default-multimodal-session"
    image_path = None
    if file:
        if not file.content_type or not file.content_type.startswith("image/"):
            raise HTTPException(status_code=400, detail="Only image uploads are supported")
        upload_dir = Path(settings.vision.upload_dir)
        upload_dir.mkdir(parents=True, exist_ok=True)
        image_path = upload_dir / f"{uuid.uuid4().hex}.upload"
        data = await file.read(settings.vision.max_image_size_mb * 1024 * 1024 + 1)
        if len(data) > settings.vision.max_image_size_mb * 1024 * 1024:
            raise HTTPException(status_code=413, detail="Image exceeds the maximum allowed size")
        image_path.write_bytes(data)

    try:
        result = await run_in_threadpool(multimodal.process, RouterRequest(
            conversation_id=conversation_id, query=query, image_path=str(image_path) if image_path else None
        ))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Multimodal service unavailable") from exc
    return MultimodalResponse(
        answer=result.answer,
        sources=[{"chunk_id": s.chunk_id, "title": s.title, "source_name": s.source_name} for s in result.sources],
        has_sufficient_context=bool(result.sources),
        chunk_ids_used=[s.chunk_id for s in result.sources],
        clarification_needed=result.clarification_needed,
        image_description=result.image_description,
    )
