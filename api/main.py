import sys
import os
import threading

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
for _p in (_root, os.path.join(_root, 'src')):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import httpx
from sqlalchemy import text
from chatbot.db.engine import engine
from chatbot.config import settings
from chatbot.vectorstore.faiss_store import faiss_store
from api.routes import knowledge, ingestion, multimodal, medical, arxiv, sentiment, multilingual, appointments
from chatbot.ingestion.scheduler import scheduler


def _warm_domain_bots():
    """Load Task 3/4 indexes + models in the background so the first request is fast."""
    from chatbot.medical.service import medical_bot
    from chatbot.arxiv.service import arxiv_expert
    for bot in (medical_bot, arxiv_expert):
        try:
            bot.load()
        except Exception as e:  # index not built yet - routes will return 503 with instructions
            print(f"[warmup] {type(bot).__name__}: {e}")
    try:
        if medical_bot.ner is not None:
            medical_bot.ner.extract("warm up fever")
        from chatbot.domains.reranker import reranker
        reranker.available
        from chatbot.domains.llm import llm
        llm.generate("ok", max_tokens=2, num_ctx=512)
    except Exception:
        pass


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        scheduler.start()
    except Exception as e:
        print(f"[scheduler] Could not start scheduler: {e}")
    threading.Thread(target=_warm_domain_bots, daemon=True).start()
    yield
    try:
        if scheduler.running:
            scheduler.stop()
    except Exception:
        pass


app = FastAPI(title="GenAI Chatbot API", version="0.2.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(knowledge.router, prefix="/api/v1/knowledge", tags=["knowledge"])
app.include_router(knowledge.router, prefix="/api/v1", tags=["knowledge"])
app.include_router(ingestion.router, prefix="/api/v1/ingestion", tags=["ingestion"])
app.include_router(multimodal.router, prefix="/api/v1/multimodal", tags=["multimodal"])
app.include_router(multimodal.router, prefix="/api/v1", tags=["multimodal"])
app.include_router(medical.router, prefix="/api/v1/medical", tags=["task3-medical"])
app.include_router(arxiv.router, prefix="/api/v1/arxiv", tags=["task4-arxiv"])
app.include_router(sentiment.router, prefix="/api/v1/sentiment", tags=["task5-sentiment"])
app.include_router(sentiment.feedback_router, prefix="/api/v1", tags=["task5-sentiment"])
app.include_router(multilingual.router, prefix="/api/v1/multilingual", tags=["task6-multilingual"])
app.include_router(appointments.router, prefix="/api/v1/appointments", tags=["hospital-appointments"])

@app.get("/health")
@app.get("/api/v1/health")
def health_check():
    database = "connected"
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except Exception:
        database = "disconnected"
    try:
        ollama_url = settings.llm.base_url.rstrip("/").replace("localhost", "127.0.0.1", 1)
        with httpx.Client(timeout=1.5) as client:
            ollama_available = client.get(f"{ollama_url}/api/tags").is_success
    except Exception:
        ollama_available = False
    return {
        "status": "ok" if database == "connected" else "degraded",
        "database": database,
        "faiss_vectors": getattr(faiss_store, "count", 0),
        "ollama_available": ollama_available,
        "embedding_model": settings.embeddings.model_name,
        "medical_index_ready": _ready("medical"),
        "arxiv_index_ready": _ready("arxiv"),
        "sentiment_ready": _ready("sentiment"),
        "multilingual_ready": _ready("multilingual"),
    }


def _ready(name: str) -> bool:
    try:
        if name == "sentiment":
            from chatbot.sentiment.analyzer import sentiment_analyzer
            return bool(settings.sentiment.enabled) and (not settings.sentiment.use_model or sentiment_analyzer.model_available)
        if name == "multilingual":
            from chatbot.multilingual.detector import language_detector
            return bool(settings.multilingual.enabled) and (language_detector._get_lingua() is not None or True)
        from chatbot.medical.service import medical_bot
        from chatbot.arxiv.service import arxiv_expert
        bot = medical_bot if name == "medical" else arxiv_expert
        return bool(bot.ready or (hasattr(bot, "index") and bot.index.exists))
    except Exception:
        return False
