"""Task 4 API - arXiv Computer-Science expert."""
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from chatbot.arxiv.service import LEVELS, arxiv_expert

router = APIRouter()
LEVEL_PATTERN = "^(" + "|".join(LEVELS) + ")$"


class Filters(BaseModel):
    categories: Optional[List[str]] = None
    year_from: Optional[int] = None
    year_to: Optional[int] = None
    author: Optional[str] = None


class SearchRequest(Filters):
    query: str = Field(..., min_length=2, max_length=500)
    top_k: int = Field(10, ge=1, le=50)


class ChatRequest(Filters):
    message: str = Field(..., min_length=1, max_length=2000)
    session_id: Optional[str] = None
    level: str = Field("intermediate", pattern=LEVEL_PATTERN)
    top_k: int = Field(4, ge=1, le=8)


class OverviewRequest(Filters):
    query: str = Field(..., min_length=2, max_length=500)
    top_k: int = Field(5, ge=2, le=8)
    level: str = Field("intermediate", pattern=LEVEL_PATTERN)


class GraphRequest(Filters):
    query: str = Field(..., min_length=2, max_length=500)
    top_k: int = Field(40, ge=10, le=100)


def _bot():
    try:
        return arxiv_expert.load()
    except FileNotFoundError as e:
        raise HTTPException(503, str(e))


def _filters(r: Filters) -> dict:
    return {"categories": r.categories or None, "year_from": r.year_from, "year_to": r.year_to,
            "author": r.author or None}


@router.post("/search")
def search(req: SearchRequest):
    return {"results": _bot().search(req.query, top_k=req.top_k, **_filters(req))}


@router.get("/search")
def search_get(
    q: str = Query(..., min_length=2, max_length=500),
    top_k: int = Query(10, ge=1, le=50),
    categories: Optional[List[str]] = Query(None),
    year_from: Optional[int] = Query(None),
    year_to: Optional[int] = Query(None),
    author: Optional[str] = Query(None),
):
    """GET form for links and simple clients; the UI uses the richer POST form."""
    return {"results": _bot().search(
        q, top_k=top_k, categories=categories, year_from=year_from,
        year_to=year_to, author=author or None,
    )}


@router.get("/paper/{arxiv_id:path}/summary")
def summary(arxiv_id: str, level: str = Query("intermediate", pattern=LEVEL_PATTERN)):
    out = _bot().summarize(arxiv_id, level)
    if not out:
        raise HTTPException(404, f"Paper {arxiv_id} not in index")
    return out


@router.get("/paper/{arxiv_id:path}/similar")
def similar(arxiv_id: str, top_k: int = 5):
    return {"results": _bot().similar(arxiv_id, top_k)}


@router.get("/paper/{arxiv_id:path}")
def paper(arxiv_id: str):
    p = _bot().paper(arxiv_id)
    if not p:
        raise HTTPException(404, f"Paper {arxiv_id} not in index")
    return p


@router.post("/session")
def new_session():
    return {"session_id": _bot().new_session()}


@router.post("/chat")
def chat(req: ChatRequest):
    return _bot().chat(req.message, session_id=req.session_id, level=req.level, top_k=req.top_k, **_filters(req))


@router.post("/overview")
def overview(req: OverviewRequest):
    return _bot().topic_overview(req.query, top_k=req.top_k, level=req.level, **_filters(req))


@router.post("/concepts/graph")
def concept_graph(req: GraphRequest):
    return _bot().concept_graph(req.query, top_k=req.top_k, **_filters(req))


@router.post("/map")
def paper_map(req: GraphRequest):
    return _bot().paper_map(req.query, top_k=max(req.top_k, 60), **_filters(req))


@router.get("/trend")
def trend(concept: str = Query(..., min_length=2), categories: Optional[List[str]] = Query(None)):
    return _bot().concept_trend(concept, categories)


@router.get("/stats")
def stats():
    return _bot().stats()
