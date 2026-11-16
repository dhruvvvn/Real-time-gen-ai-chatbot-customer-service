"""Unit tests for Task 6: Language detection, Hinglish, prior, translation spans & context."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from api.schemas import DetectLanguageRequest
from chatbot.multilingual.context import (
    MultilingualState,
    detect_language_preference,
    localized_clarification,
    resolve_response_language,
    rewrite_cross_lingual_query,
)
from chatbot.multilingual.detector import LanguageDetector
from chatbot.multilingual.translator import Translator, mask_protected_spans, restore_protected_spans


def test_script_and_language_detection():
    det = LanguageDetector(use_lingua=False)

    assert det.detect("What is the warranty for SmartWidget Pro?").primary == "en"
    assert det.detect("स्मार्टविजेट प्रो की वारंटी क्या है?").primary == "hi"
    assert det.detect("¿Cuál es la garantía del producto?").primary == "es"
    assert det.detect("Quelle est la garantie du produit ?").primary == "fr"


def test_hinglish_and_mixed_detection():
    det = LanguageDetector(use_lingua=False)
    res = det.detect("Mera SmartWidget Pro restart nahi ho raha, what should I do?")
    assert res.primary == "hinglish"
    assert res.is_mixed is True
    assert len(res.segments) >= 2


def test_conversation_prior_resolves_ambiguous_short():
    det = LanguageDetector(use_lingua=False)
    assert det.detect("no", prior_langs=["es", "es"]).primary == "es"
    assert det.detect("ok", prior_langs=["fr", "fr"]).primary == "fr"


def test_protected_spans_roundtrip():
    text = "Check SmartWidget Pro model SW-200 at https://example.com/help"
    masked, mapping = mask_protected_spans(text)
    assert "SmartWidget Pro" not in masked
    assert "SW-200" not in masked
    assert "https://example.com/help" not in masked
    assert restore_protected_spans(masked, mapping) == text


def test_hinglish_pivot_translation_preserves_product():
    tr = Translator(backend="none")
    pivot, used = tr.to_pivot("Mera SmartWidget Pro kaam nahi kar raha", "hinglish")
    assert used is True
    assert "SmartWidget Pro" in pivot
    assert "not working" in pivot.lower()


def test_preference_commands_and_response_policy():
    assert detect_language_preference("Please reply in Spanish") == "es"
    assert detect_language_preference("हिंदी में बताओ") == "hi"
    assert detect_language_preference("Réponds en français s'il te plaît") == "fr"

    state = MultilingualState(preferred_lang="es")
    assert resolve_response_language("en", state) == "es"
    assert resolve_response_language("en", state, explicit_override="fr") == "fr"
    assert resolve_response_language("hi", MultilingualState()) == "hi"


def test_cross_lingual_followup_rewriting():
    rewritten, changed = rewrite_cross_lingual_query(
        "How do I turn it on?",
        ["What is the warranty for SmartWidget Pro?"],
        ["SmartWidget Pro"],
    )
    assert changed is True
    assert "SmartWidget Pro" in rewritten


def test_localized_clarification():
    assert "imagen" in localized_clarification("missing_image", "es").lower()
    assert "image" in localized_clarification("missing_image", "fr").lower()
    assert "तस्वीर" in localized_clarification("missing_image", "hi")


def test_task6_api_schema():
    req = DetectLanguageRequest(text="Hola", prior_langs=["es"])
    assert req.prior_langs == ["es"]


def test_end_to_end_multilingual_context_retention():
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from chatbot.conversation.pipeline import ConversationPipeline, PipelineRequest
    from chatbot.db.engine import Base
    from chatbot.generation.generator import ResponseGenerator
    from chatbot.memory.manager import MemoryManager
    from chatbot.multimodal.router import MultimodalRouter
    from chatbot.retrieval.retriever import RetrievalResult
    from chatbot.sentiment.analyzer import SentimentAnalyzer

    sqlite_engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=sqlite_engine)
    SessionTesting = sessionmaker(autocommit=False, autoflush=False, bind=sqlite_engine)

    memory = MemoryManager(session_factory=SessionTesting)
    seen_queries: list[str] = []

    class MockRetriever:
        def retrieve(self, query, top_k=None, source_filter=None):
            seen_queries.append(query)
            return [RetrievalResult(
                chunk_id=10,
                content="The SmartWidget Pro includes a one-year limited warranty.",
                score=0.95,
                document_title="SmartWidget Support",
                source_name="sample",
            )]

    gen = ResponseGenerator()
    gen.retriever = MockRetriever()

    class MockLLM:
        def generate(self, prompt, system=None, **kwargs):
            return "SmartWidget Pro has a 1-year warranty."

    gen.llm = MockLLM()
    router = MultimodalRouter(memory=memory, retriever=MockRetriever(), generator=gen)
    pipe = ConversationPipeline(
        memory=memory,
        router=router,
        detector=LanguageDetector(use_lingua=False),
        trans=Translator(backend="none"),
        analyzer=SentimentAnalyzer(use_model=False),
    )

    conv_id = memory.create_conversation()

    # Turn 1: English introduces SmartWidget Pro
    t1 = pipe.process(PipelineRequest(
        conversation_id=conv_id,
        query="What is the warranty for SmartWidget Pro?",
    ))
    assert t1.language is not None and t1.language.primary == "en"
    assert "SmartWidget Pro" in t1.active_entities

    # Turn 2: Hinglish code-mixed follow-up without repeating "Pro"
    t2 = pipe.process(PipelineRequest(
        conversation_id=conv_id,
        query="Mera device kaam nahi kar raha, how do I turn it on?",
    ))
    assert t2.language is not None and t2.language.primary == "hinglish"
    assert t2.language.is_mixed is True
    assert t2.was_rewritten is True
    assert "SmartWidget Pro" in t2.rewritten_query

    # Turn 3: Spanish turn + short ambiguous follow-up ("no")
    t3 = pipe.process(PipelineRequest(
        conversation_id=conv_id,
        query="¿Cuál es la garantía del producto?",
    ))
    assert t3.language is not None and t3.language.primary == "es"
    assert t3.target_lang == "es"

    t4 = pipe.process(PipelineRequest(
        conversation_id=conv_id,
        query="no",
    ))
    assert t4.language is not None and t4.language.primary == "es"

