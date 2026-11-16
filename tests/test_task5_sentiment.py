"""Unit tests for Task 5: Sentiment analysis, trend tracking, tone policy & pipeline."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from api.schemas import FeedbackRequest, SentimentAnalyzeRequest, UnifiedChatResponse
from chatbot.sentiment.analyzer import SentimentAnalyzer, SentimentResult
from chatbot.sentiment.policy import decide_tone
from chatbot.sentiment.tracker import compute_trend


def test_lexicon_positive_negative_neutral():
    analyzer = SentimentAnalyzer(use_model=False)

    pos = analyzer.analyze("Thank you so much, this solved my problem and works great!")
    assert pos.label == "positive"
    assert pos.polarity > 0
    assert "gratitude" in pos.emotions
    assert pos.source == "lexicon"

    neg = analyzer.analyze("This SmartWidget is completely broken and terrible!")
    assert neg.label == "negative"
    assert neg.polarity < 0

    neu = analyzer.analyze("What is the warranty period for SmartWidget Pro?")
    assert neu.label == "neutral"


def test_negation_and_sarcasm_override():
    analyzer = SentimentAnalyzer(use_model=False)

    negated = analyzer.analyze("This is not good at all, it is not working.")
    assert negated.label == "negative"

    sarcastic = analyzer.analyze("Great, it broke again right after charging!")
    assert sarcastic.label == "negative"
    assert "frustration" in sarcastic.emotions


def test_multilingual_sentiment_cues():
    analyzer = SentimentAnalyzer(use_model=False)

    hi_neg = analyzer.analyze("मेरा डिवाइस बहुत खराब है और काम नहीं कर रहा।")
    assert hi_neg.label == "negative"

    es_pos = analyzer.analyze("¡Muchas gracias, funciona perfecto!")
    assert es_pos.label == "positive"

    fr_neg = analyzer.analyze("C'est nul, le produit est cassé et ne fonctionne pas.")
    assert fr_neg.label == "negative"


def test_trend_streak_and_direction():
    worsening = compute_trend([0.4, 0.1, -0.5, -0.8], ["positive", "neutral", "negative", "negative"])
    assert worsening.negative_streak == 2
    assert worsening.trend == "worsening"
    assert worsening.rolling < 0

    improving = compute_trend([-0.7, -0.4, 0.2, 0.6], ["negative", "negative", "neutral", "positive"])
    assert improving.negative_streak == 0
    assert improving.trend == "improving"


def test_tone_policy_table():
    neg_mild = SentimentResult(label="negative", score=0.7, polarity=-0.4, intensity=0.5, emotions=[])
    t_ack = decide_tone(neg_mild)
    assert t_ack.strategy == "acknowledge"
    assert not t_ack.handoff_suggested

    neg_angry = SentimentResult(label="negative", score=0.9, polarity=-0.8, intensity=0.9, emotions=["anger"])
    t_apo = decide_tone(neg_angry)
    assert t_apo.strategy == "apologize"
    assert not t_apo.handoff_suggested

    streak_trend = compute_trend([-0.6, -0.8], ["negative", "negative"])
    t_esc = decide_tone(neg_mild, streak_trend, conversation_id="12345678-abcd", escalation_streak=2)
    assert t_esc.strategy == "escalate"
    assert t_esc.handoff_suggested
    assert "CS-12345678" in (t_esc.handoff_message or "")

    confused = SentimentResult(label="neutral", score=0.8, polarity=0.0, intensity=0.3, emotions=["confusion"])
    assert decide_tone(confused).strategy == "simplify"

    urgent = SentimentResult(label="neutral", score=0.8, polarity=0.0, intensity=0.3, emotions=["urgency"])
    assert decide_tone(urgent).strategy == "prioritize"

    pos = SentimentResult(label="positive", score=0.9, polarity=0.8, intensity=0.7, emotions=["gratitude"])
    assert decide_tone(pos).strategy == "warm"


def test_task5_api_schemas():
    req = SentimentAnalyzeRequest(text="Thanks!")
    assert req.text == "Thanks!"
    fb = FeedbackRequest(conversation_id="c1", message_id=1, thumbs="up", csat=5)
    assert fb.csat == 5
    resp = UnifiedChatResponse(answer="ok", sources=[], handoff_suggested=False)
    assert resp.target_lang == "en"


def test_end_to_end_sentiment_pipeline_and_escalation():
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from chatbot.conversation.pipeline import ConversationPipeline, PipelineRequest
    from chatbot.db.engine import Base
    from chatbot.generation.generator import ResponseGenerator
    from chatbot.memory.manager import MemoryManager
    from chatbot.multimodal.router import MultimodalRouter
    from chatbot.retrieval.retriever import RetrievalResult

    sqlite_engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=sqlite_engine)
    SessionTesting = sessionmaker(autocommit=False, autoflush=False, bind=sqlite_engine)

    memory = MemoryManager(session_factory=SessionTesting)

    class MockRetriever:
        def retrieve(self, query, top_k=None, source_filter=None):
            return [RetrievalResult(
                chunk_id=1,
                content="Charge SmartWidget Pro for 30 minutes and hold power for 3 seconds.",
                score=0.92,
                document_title="SmartWidget Support",
                source_name="sample",
            )]

    gen = ResponseGenerator()
    gen.retriever = MockRetriever()

    class MockOfflineLLM:
        def generate(self, *args, **kwargs):
            raise RuntimeError("offline")

    gen.llm = MockOfflineLLM()
    router = MultimodalRouter(memory=memory, retriever=MockRetriever(), generator=gen)
    pipe = ConversationPipeline(
        memory=memory,
        router=router,
        analyzer=SentimentAnalyzer(use_model=False),
    )

    conv_id = memory.create_conversation()

    # Turn 1: Mild frustration -> acknowledge, no handoff yet
    r1 = pipe.process(PipelineRequest(
        conversation_id=conv_id,
        query="My SmartWidget Pro is broken and still not working!",
        enable_multilingual=False,
    ))
    assert r1.sentiment is not None and r1.sentiment.label == "negative"
    assert r1.tone is not None and r1.tone.strategy in ("acknowledge", "apologize")
    assert r1.handoff_suggested is False

    # Turn 2: Second consecutive negative turn -> escalate + ticket reference
    r2 = pipe.process(PipelineRequest(
        conversation_id=conv_id,
        query="This is the 3rd time it failed today, nothing works!",
        enable_multilingual=False,
    ))
    assert r2.sentiment is not None and r2.sentiment.label == "negative"
    assert r2.trend is not None and r2.trend.negative_streak == 2
    assert r2.handoff_suggested is True
    assert "CS-" in r2.answer

    # Record CSAT feedback on assistant message
    assert r2.assistant_message_id is not None
    updated = memory.update_message_metadata(r2.assistant_message_id, {"feedback": {"csat": 5, "thumbs": "up"}})
    assert updated["feedback"]["csat"] == 5

