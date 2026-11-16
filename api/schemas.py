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


# --- Task 5: Sentiment Analysis ---
class SentimentAnalyzeRequest(BaseModel):
    text: str


class SentimentResultSchema(BaseModel):
    label: str
    score: float
    polarity: float
    intensity: float
    emotions: List[str] = Field(default_factory=list)
    scores: dict[str, float] = Field(default_factory=dict)
    source: str = "model"
    overridden: Optional[str] = None


class SentimentTrendSchema(BaseModel):
    turns: int = 0
    rolling: float = 0.0
    trend: str = "stable"
    negative_streak: int = 0
    history: List[float] = Field(default_factory=list)
    labels: List[str] = Field(default_factory=list)


class ToneDirectiveSchema(BaseModel):
    strategy: str = "standard"
    template_prefix: str = ""
    handoff_suggested: bool = False
    handoff_message: Optional[str] = None
    modifiers: List[str] = Field(default_factory=list)
    reasons: List[str] = Field(default_factory=list)


class FeedbackRequest(BaseModel):
    conversation_id: str
    message_id: Optional[int] = None
    thumbs: Optional[str] = None                 # "up" | "down"
    csat: Optional[int] = Field(default=None, ge=1, le=5)
    comment: Optional[str] = None


class FeedbackResponse(BaseModel):
    status: str
    message_id: Optional[int] = None


# --- Task 6: Multilingual Conversations ---
class LanguageSegmentSchema(BaseModel):
    text: str
    lang: str


class LanguageResultSchema(BaseModel):
    primary: str
    confidence: float
    segments: List[LanguageSegmentSchema] = Field(default_factory=list)
    is_mixed: bool = False
    script: str = "latin"
    secondary: Optional[str] = None
    ambiguous_short: bool = False
    source: str = "lingua"


class DetectLanguageRequest(BaseModel):
    text: str
    prior_langs: List[str] = Field(default_factory=list)


class UnifiedChatResponse(MultimodalResponse):
    degraded: bool = False
    user_message_id: Optional[int] = None
    assistant_message_id: Optional[int] = None
    sentiment: Optional[SentimentResultSchema] = None
    trend: Optional[SentimentTrendSchema] = None
    tone: Optional[ToneDirectiveSchema] = None
    handoff_suggested: bool = False
    language: Optional[LanguageResultSchema] = None
    target_lang: str = "en"
    pivot_query: str = ""
    rewritten_query: str = ""
    was_rewritten: bool = False
    active_entities: List[str] = Field(default_factory=list)

