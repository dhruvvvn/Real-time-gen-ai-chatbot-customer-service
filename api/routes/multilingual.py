"""Task 6 (& unified Task 5+6) - Multilingual chat, language detection, and state routes."""
import uuid
from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from starlette.concurrency import run_in_threadpool

from api.schemas import (
    DetectLanguageRequest,
    LanguageResultSchema,
    UnifiedChatResponse,
)
from chatbot.config import settings
from chatbot.conversation.pipeline import PipelineRequest, conversation_pipeline
from chatbot.memory.manager import MemoryManager
from chatbot.multilingual.detector import language_detector

router = APIRouter()
memory = MemoryManager()


@router.post("/detect", response_model=LanguageResultSchema)
def detect_language(req: DetectLanguageRequest):
    res = language_detector.detect(req.text, prior_langs=req.prior_langs or None)
    return LanguageResultSchema(**res.to_dict())


@router.get("/conversations/{conversation_id}/state")
def conversation_multilingual_state(conversation_id: str):
    try:
        conv_meta = memory.get_conversation_metadata(conversation_id)
        messages = memory.get_history(conversation_id, limit=100)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Conversation not found") from exc

    turns = []
    for idx, msg in enumerate(messages, 1):
        meta = msg.metadata or {}
        turns.append({
            "turn": idx,
            "role": msg.role,
            "content": msg.content,
            "lang": meta.get("lang") or meta.get("target_lang"),
            "is_mixed": meta.get("is_mixed", False),
            "pivot_en": meta.get("pivot_en"),
            "sentiment": meta.get("sentiment"),
            "strategy": meta.get("strategy"),
        })
    return {
        "conversation_id": conversation_id,
        "ml_state": conv_meta.get("ml_state") or {},
        "sentiment": conv_meta.get("sentiment") or {},
        "turns": turns,
    }


@router.post("/chat", response_model=UnifiedChatResponse)
async def unified_multilingual_chat(
    conversation_id: str = Form("default-care-session"),
    query: str = Form(""),
    preferred_lang: str = Form("auto"),
    enable_sentiment: bool = Form(True),
    enable_multilingual: bool = Form(True),
    file: UploadFile | None = File(None),
):
    conversation_id = (conversation_id or "").strip() or "default-care-session"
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
        res = await run_in_threadpool(
            conversation_pipeline.process,
            PipelineRequest(
                conversation_id=conversation_id,
                query=query,
                image_path=str(image_path) if image_path else None,
                preferred_lang=preferred_lang,
                enable_sentiment=enable_sentiment,
                enable_multilingual=enable_multilingual,
            ),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Unified chat service unavailable: {exc}") from exc

    return UnifiedChatResponse(
        answer=res.answer,
        sources=[{"chunk_id": s.chunk_id, "title": s.title, "source_name": s.source_name} for s in res.sources],
        has_sufficient_context=bool(res.sources),
        chunk_ids_used=[s.chunk_id for s in res.sources],
        clarification_needed=res.clarification_needed,
        image_description=res.image_description,
        degraded=res.degraded,
        user_message_id=res.user_message_id,
        assistant_message_id=res.assistant_message_id,
        sentiment=res.sentiment.to_dict() if res.sentiment else None,
        trend=res.trend.to_dict() if res.trend else None,
        tone=res.tone.to_dict() if res.tone else None,
        handoff_suggested=res.handoff_suggested,
        language=res.language.to_dict() if res.language else None,
        target_lang=res.target_lang,
        pivot_query=res.pivot_query,
        rewritten_query=res.rewritten_query,
        was_rewritten=res.was_rewritten,
        active_entities=res.active_entities,
    )
