"""Task 5 - Sentiment analysis, conversation timeline, and CSAT feedback routes."""
from fastapi import APIRouter, HTTPException
from starlette.concurrency import run_in_threadpool

from api.schemas import (
    FeedbackRequest,
    FeedbackResponse,
    SentimentAnalyzeRequest,
    SentimentResultSchema,
)
from chatbot.memory.manager import MemoryManager
from chatbot.sentiment.analyzer import sentiment_analyzer

router = APIRouter()
feedback_router = APIRouter()
memory = MemoryManager()


@router.post("/analyze", response_model=SentimentResultSchema)
async def analyze_sentiment(req: SentimentAnalyzeRequest):
    res = await run_in_threadpool(sentiment_analyzer.analyze, req.text)
    return SentimentResultSchema(**res.to_dict())


@router.get("/conversations/{conversation_id}")
def conversation_sentiment_timeline(conversation_id: str):
    try:
        conv_meta = memory.get_conversation_metadata(conversation_id)
        messages = memory.get_history(conversation_id, limit=100)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Conversation not found") from exc

    turns = []
    for idx, msg in enumerate(messages, 1):
        if msg.role == "user":
            s = (msg.metadata or {}).get("sentiment")
            turns.append({
                "turn": idx,
                "message_id": msg.id,
                "content": msg.content,
                "sentiment": s,
            })
    return {
        "conversation_id": conversation_id,
        "summary": conv_meta.get("sentiment") or {},
        "turns": turns,
    }


@feedback_router.post("/feedback", response_model=FeedbackResponse)
def submit_feedback(req: FeedbackRequest):
    try:
        conv_meta = memory.get_conversation_metadata(req.conversation_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Conversation not found") from exc

    payload = {
        "thumbs": req.thumbs,
        "csat": req.csat,
        "comment": req.comment,
    }
    if req.message_id is not None:
        try:
            msg_int = int(req.message_id)
            memory.update_message_metadata(msg_int, {"feedback": payload})
        except (ValueError, TypeError):
            pass

    fb_list = list(conv_meta.get("feedback") or [])
    fb_list.append({"message_id": req.message_id, **payload})
    memory.update_conversation_metadata(req.conversation_id, {"feedback": fb_list})
    return FeedbackResponse(status="recorded", message_id=req.message_id if isinstance(req.message_id, int) else None)
