import sys
import os

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'src')))

from fastapi import FastAPI
import httpx
from sqlalchemy import text
from chatbot.db.engine import engine
from chatbot.config import settings
from chatbot.vectorstore.faiss_store import faiss_store
from api.routes import knowledge, ingestion, multimodal
from chatbot.ingestion.scheduler import scheduler

app = FastAPI(title="GenAI Chatbot API", version="0.1.0")

@app.on_event("startup")
def startup_event():
    scheduler.start()

@app.on_event("shutdown")
def shutdown_event():
    scheduler.stop()

app.include_router(knowledge.router, prefix="/api/v1/knowledge", tags=["knowledge"])
app.include_router(knowledge.router, prefix="/api/v1", tags=["knowledge"])
app.include_router(ingestion.router, prefix="/api/v1/ingestion", tags=["ingestion"])
app.include_router(multimodal.router, prefix="/api/v1", tags=["multimodal"])

@app.get("/health")
def health_check():
    database = "connected"
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except Exception:
        database = "disconnected"
    try:
        ollama_url = settings.llm.base_url.rstrip("/").replace("localhost", "127.0.0.1", 1)
        with httpx.Client(timeout=1) as client:
            ollama_available = client.get(f"{ollama_url}/api/tags").is_success
    except httpx.HTTPError:
        ollama_available = False
    return {
        "status": "ok" if database == "connected" else "degraded",
        "database": database,
        "faiss_vectors": faiss_store.count,
        "ollama_available": ollama_available,
        "embedding_model": settings.embeddings.model_name,
    }
