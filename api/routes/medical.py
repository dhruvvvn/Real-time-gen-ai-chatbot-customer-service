"""Task 3 API - Medical Q&A over MedQuAD."""
from typing import List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from chatbot.medical.service import medical_bot

router = APIRouter()


class MedicalAskRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=1000)
    mode: str = Field("extractive", pattern="^(extractive|generative)$")
    top_k: int = Field(5, ge=1, le=10)
    qtype_filter: Optional[str] = None
    source_filter: Optional[str] = None


class MedicalEntity(BaseModel):
    text: str
    label: str
    start: int
    end: int
    source: str
    score: float


class MedicalSource(BaseModel):
    id: str
    question: str
    focus: str
    qtype: str
    source: str
    source_name: str
    url: str
    answer_preview: str
    confidence: float
    dense_score: float
    bm25_score: float
    dense_rank: Optional[int] = None
    bm25_rank: Optional[int] = None


class MedicalAskResponse(BaseModel):
    answer: str
    mode: str
    intent: str
    intent_label: str
    intent_confidence: float
    entities: List[MedicalEntity]
    entity_groups: dict
    sources: List[MedicalSource]
    confidence: float
    disclaimer: str
    safety_flags: List[str]
    latency_ms: int
    related_questions: List[str]


class NERRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=3000)


def _bot():
    try:
        return medical_bot.load()
    except FileNotFoundError as e:
        raise HTTPException(503, str(e))


@router.post("/ask", response_model=MedicalAskResponse)
def ask(req: MedicalAskRequest):
    return _bot().ask(req.question, mode=req.mode, top_k=req.top_k,
                      qtype_filter=req.qtype_filter, source_filter=req.source_filter).__dict__


@router.post("/entities")
def entities(req: NERRequest):
    bot = _bot()
    ents = bot.ner.extract(req.text)
    return {"entities": [e.to_dict() for e in ents], "groups": bot.ner.group(ents)}


@router.get("/stats")
def stats():
    return _bot().stats()
