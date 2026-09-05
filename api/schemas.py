from pydantic import BaseModel, Field
from typing import List, Optional

class QueryRequest(BaseModel):
    query: str
    source_filter: Optional[str] = None

class SearchRequest(QueryRequest):
    top_k: int = 5

class Citation(BaseModel):
    chunk_id: int
    title: str
    source_name: str

class QueryResponse(BaseModel):
    answer: str
    sources: List[Citation]
    has_sufficient_context: bool = True
    chunk_ids_used: List[int] = Field(default_factory=list)

class SearchResult(BaseModel):
    chunk_id: int
    content: str
    score: float
    document_title: str
    source_name: str

class SearchResponse(BaseModel):
    results: List[SearchResult]

class IngestionStatusResponse(BaseModel):
    runs: List[dict]

class SourceResponse(BaseModel):
    id: int
    name: str
    type: str
    enabled: bool
    document_count: int
    chunk_count: int

class IngestionRunResponse(BaseModel):
    run_id: int
    source_id: int
    status: str
    message: str

class TriggerRequest(BaseModel):
    source_name: Optional[str] = None

class TriggerResponse(BaseModel):
    run_ids: List[int]
    message: str

class ConversationResponse(BaseModel):
    conversation_id: str

class MessageResponse(BaseModel):
    role: str
    content: str
    image_path: Optional[str] = None
    image_description: Optional[str] = None
    retrieved_chunk_ids: List[int] = Field(default_factory=list)

class ConversationHistoryResponse(BaseModel):
    conversation_id: str
    messages: List[MessageResponse]

class MultimodalResponse(QueryResponse):
    clarification_needed: bool = False
    image_description: Optional[str] = None
