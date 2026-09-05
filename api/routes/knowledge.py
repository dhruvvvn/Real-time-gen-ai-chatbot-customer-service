from fastapi import APIRouter
from api.schemas import QueryRequest, QueryResponse, Citation, SearchRequest, SearchResponse, SearchResult
from chatbot.generation.generator import ResponseGenerator

router = APIRouter()
generator = ResponseGenerator()

@router.post("/query", response_model=QueryResponse)
def query_knowledge_base(request: QueryRequest):
    result = generator.generate(request.query, source_filter=request.source_filter)
    
    citations = [
        Citation(chunk_id=c.chunk_id, title=c.title, source_name=c.source_name)
        for c in result.sources
    ]
    
    return QueryResponse(
        answer=result.answer,
        sources=citations,
        has_sufficient_context=bool(result.sources),
        chunk_ids_used=result.chunk_ids_used,
    )

@router.post("/chat", response_model=QueryResponse)
def chat(request: QueryRequest):
    return query_knowledge_base(request)

@router.post("/search", response_model=SearchResponse)
def search(request: SearchRequest):
    results = generator.retriever.retrieve(
        request.query, top_k=request.top_k, source_filter=request.source_filter
    )
    return SearchResponse(results=[SearchResult(
        chunk_id=r.chunk_id, content=r.content, score=r.score,
        document_title=r.document_title, source_name=r.source_name
    ) for r in results])
