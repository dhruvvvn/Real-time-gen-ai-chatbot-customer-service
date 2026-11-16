import os
import yaml
from dataclasses import dataclass, field
from dotenv import load_dotenv

load_dotenv()

@dataclass
class AppConfig:
    name: str = "GenAI Chatbot"
    version: str = "0.1.0"
    log_level: str = "INFO"

@dataclass
class DatabaseConfig:
    host: str = os.getenv("DB_HOST", "localhost")
    port: int = int(os.getenv("DB_PORT", "5432"))
    user: str = os.getenv("DB_USER", "postgres")
    password: str = os.getenv("DB_PASSWORD", "postgres")
    name: str = os.getenv("DB_NAME", "chatbot_db")
    pool_size: int = 5
    max_overflow: int = 10

    @property
    def url(self) -> str:
        return f"postgresql://{self.user}:{self.password}@{self.host}:{self.port}/{self.name}"

@dataclass
class FaissConfig:
    index_path: str = "data/faiss_indexes/knowledge.index"
    dimension: int = 384

@dataclass
class EmbeddingsConfig:
    model_name: str = "sentence-transformers/all-MiniLM-L6-v2"
    normalize: bool = True

@dataclass
class LLMConfig:
    provider: str = "ollama"
    model_name: str = "mistral"
    base_url: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")

@dataclass
class IngestionConfig:
    chunk_size: int = 1000
    chunk_overlap: int = 200
    min_chunk_size: int = 100

@dataclass
class RetrievalConfig:
    top_k: int = 5
    relevance_threshold: float = 0.3

@dataclass
class VisionConfig:
    vlm_model: str = "llava:latest"
    max_image_size_mb: int = 5
    max_dimension: int = 2048
    upload_dir: str = "data/uploads"

@dataclass
class SentimentConfig:
    """Task 5 - sentiment analysis settings."""
    enabled: bool = True
    model_name: str = os.getenv("SENTIMENT_MODEL", "cardiffnlp/twitter-xlm-roberta-base-sentiment")
    use_model: bool = True            # False -> lexicon only (fast, offline)
    escalation_streak: int = 2        # consecutive negative turns before a human hand-off is offered
    high_intensity: float = 0.75      # intensity at/above which negative replies switch to apology mode
    history_window: int = 6

@dataclass
class MultilingualConfig:
    """Task 6 - multilingual conversation settings."""
    enabled: bool = True
    supported_languages: list = field(default_factory=lambda: ["en", "hi", "es", "fr", "hinglish"])
    pivot_language: str = "en"
    translator_backend: str = os.getenv("TRANSLATOR_BACKEND", "nllb")   # nllb | opus | none
    nllb_model: str = "facebook/nllb-200-distilled-600M"
    opus_model_pattern: str = "Helsinki-NLP/opus-mt-{src}-{tgt}"
    generation_mode: str = "pivot"    # pivot: answer in English then translate | direct: LLM answers in target language
    detection_confidence: float = 0.60
    protected_terms: list = field(default_factory=lambda: ["SmartWidget Pro", "SmartWidget"])

@dataclass
class Settings:
    app: AppConfig = field(default_factory=AppConfig)
    database: DatabaseConfig = field(default_factory=DatabaseConfig)
    faiss: FaissConfig = field(default_factory=FaissConfig)
    embeddings: EmbeddingsConfig = field(default_factory=EmbeddingsConfig)
    llm: LLMConfig = field(default_factory=LLMConfig)
    ingestion: IngestionConfig = field(default_factory=IngestionConfig)
    retrieval: RetrievalConfig = field(default_factory=RetrievalConfig)
    vision: VisionConfig = field(default_factory=VisionConfig)
    sentiment: SentimentConfig = field(default_factory=SentimentConfig)
    multilingual: MultilingualConfig = field(default_factory=MultilingualConfig)

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))

def load_settings(config_path: str = "config/settings.yaml") -> Settings:
    settings = Settings()
    resolved_config = config_path if os.path.exists(config_path) else os.path.join(PROJECT_ROOT, config_path)
    if os.path.exists(resolved_config):
        with open(resolved_config, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
            if data:
                if "app" in data:
                    settings.app = AppConfig(**data["app"])
                if "database" in data:
                    settings.database = DatabaseConfig(**{k: v for k, v in data["database"].items() if hasattr(DatabaseConfig, k)})
                if "faiss" in data:
                    settings.faiss = FaissConfig(**data["faiss"])
                if "embeddings" in data:
                    settings.embeddings = EmbeddingsConfig(**data["embeddings"])
                if "llm" in data:
                    settings.llm = LLMConfig(**data["llm"])
                if "ingestion" in data:
                    settings.ingestion = IngestionConfig(**data["ingestion"])
                if "retrieval" in data:
                    settings.retrieval = RetrievalConfig(**data["retrieval"])
                if "vision" in data:
                    settings.vision = VisionConfig(**data["vision"])
                if "sentiment" in data:
                    settings.sentiment = SentimentConfig(**{k: v for k, v in data["sentiment"].items() if hasattr(SentimentConfig, k)})
                if "multilingual" in data:
                    settings.multilingual = MultilingualConfig(**{
                        k: v for k, v in data["multilingual"].items()
                        if k in MultilingualConfig.__dataclass_fields__
                    })
    if not os.path.isabs(settings.faiss.index_path) and not os.path.exists(settings.faiss.index_path):
        candidate = os.path.join(PROJECT_ROOT, settings.faiss.index_path)
        if os.path.exists(os.path.dirname(candidate)):
            settings.faiss.index_path = candidate
    if not os.path.isabs(settings.vision.upload_dir) and not os.path.exists(settings.vision.upload_dir):
        settings.vision.upload_dir = os.path.join(PROJECT_ROOT, settings.vision.upload_dir)
    return settings

settings = load_settings()
