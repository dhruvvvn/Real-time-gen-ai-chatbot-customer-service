"""Unified conversation orchestrator for Tasks 5 (Sentiment) & 6 (Multilingual).

Wraps `MultimodalRouter` without breaking existing Task 1-4 endpoints:
  User Input -> Language ID (with conversation prior) -> Pivot Translation (EN)
             -> Sentiment Analysis (original text) -> Trend & Tone Policy
             -> Cross-lingual Query Rewriting -> MultimodalRouter (retrieval + VLM + memory)
             -> Language Verification / Translation -> Metadata Persistence
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from chatbot.config import settings
from chatbot.generation.generator import SourceCitation
from chatbot.memory.manager import MemoryManager
from chatbot.multilingual.context import (
    MultilingualState,
    detect_language_preference,
    extract_entities,
    resolve_response_language,
    rewrite_cross_lingual_query,
)
from chatbot.multilingual.detector import LanguageDetector, LanguageResult, language_detector
from chatbot.multilingual.translator import Translator, translator
from chatbot.multimodal.router import MultimodalRouter, RouterRequest
from chatbot.sentiment.analyzer import SentimentAnalyzer, SentimentResult, sentiment_analyzer
from chatbot.sentiment.policy import ToneDirective, decide_tone
from chatbot.sentiment.tracker import SentimentTrend, compute_trend


@dataclass
class PipelineRequest:
    conversation_id: str
    query: str = ""
    image_path: Optional[str] = None
    preferred_lang: Optional[str] = None          # "auto" | "en" | "hi" | "es" | "fr" | "hinglish"
    enable_sentiment: bool = True
    enable_multilingual: bool = True


@dataclass
class PipelineResponse:
    answer: str
    sources: list[SourceCitation] = field(default_factory=list)
    clarification_needed: bool = False
    image_description: Optional[str] = None
    degraded: bool = False
    # Task 5 fields
    sentiment: Optional[SentimentResult] = None
    trend: Optional[SentimentTrend] = None
    tone: Optional[ToneDirective] = None
    handoff_suggested: bool = False
    # Task 6 fields
    language: Optional[LanguageResult] = None
    target_lang: str = "en"
    pivot_query: str = ""
    rewritten_query: str = ""
    was_rewritten: bool = False
    active_entities: list[str] = field(default_factory=list)
    user_message_id: Optional[int] = None
    assistant_message_id: Optional[int] = None


class ConversationPipeline:
    def __init__(
        self,
        memory: MemoryManager | None = None,
        router: MultimodalRouter | None = None,
        detector: LanguageDetector | None = None,
        trans: Translator | None = None,
        analyzer: SentimentAnalyzer | None = None,
    ):
        self.memory = memory or MemoryManager()
        self.router = router or MultimodalRouter(memory=self.memory)
        self.detector = detector or language_detector
        self.translator = trans or translator
        self.analyzer = analyzer or sentiment_analyzer

    def process(self, req: PipelineRequest) -> PipelineResponse:
        conv_meta = self.memory.get_conversation_metadata(req.conversation_id)
        ml_state = MultilingualState.from_metadata(conv_meta)
        history = self.memory.get_history(
            req.conversation_id, limit=settings.sentiment.history_window, pivot=True
        )

        # --- 1. Language ID + preference + English pivot ---------------------------
        if req.enable_multilingual and settings.multilingual.enabled:
            pref_cmd = detect_language_preference(req.query)
            if pref_cmd:
                ml_state.preferred_lang = pref_cmd
            lang_res = self.detector.detect(req.query, prior_langs=ml_state.lang_history)
            target_lang = resolve_response_language(
                lang_res.primary, ml_state, explicit_override=req.preferred_lang, pref_cmd=pref_cmd
            )
            pivot_en, _ = self.translator.to_pivot(
                req.query, lang_res.primary, segments=lang_res.segments
            )
        else:
            lang_res = LanguageResult(primary="en", confidence=1.0, source="disabled")
            target_lang = "en"
            pivot_en = req.query

        # --- 2. Sentiment analysis + trend + tone policy ----------------------------
        sent_res: SentimentResult | None = None
        trend: SentimentTrend | None = None
        tone: ToneDirective | None = None
        if req.enable_sentiment and settings.sentiment.enabled and (req.query or "").strip():
            sent_res = self.analyzer.analyze(req.query)
            past_pols: list[float] = []
            past_labels: list[str] = []
            for m in history:
                if m.role == "user" and isinstance(m.metadata, dict) and "sentiment" in m.metadata:
                    s_meta = m.metadata["sentiment"]
                    past_pols.append(float(s_meta.get("polarity", 0.0)))
                    past_labels.append(str(s_meta.get("label", "neutral")))
            past_pols.append(sent_res.polarity)
            past_labels.append(sent_res.label)
            trend = compute_trend(past_pols, past_labels, window=settings.sentiment.history_window)
            tone = decide_tone(sent_res, trend, conversation_id=req.conversation_id)

        # --- 3. Cross-lingual follow-up rewriting -----------------------------------
        history_pivots = [m.content for m in history if m.role == "user" and m.content]
        rewritten_pivot, was_rewritten = rewrite_cross_lingual_query(
            pivot_en, history_pivots, ml_state.active_entities
        )
        new_entities = extract_entities(rewritten_pivot or pivot_en)
        for ent in new_entities:
            if ent in ml_state.active_entities:
                ml_state.active_entities.remove(ent)
            ml_state.active_entities.append(ent)
        ml_state.active_entities = ml_state.active_entities[-5:]

        # --- 4. Core MultimodalRouter (retrieval + vision + memory) -----------------
        gen_lang = (
            target_lang
            if settings.multilingual.generation_mode == "direct"
            else settings.multilingual.pivot_language
        )
        user_meta = {
            "lang": lang_res.primary,
            "lang_conf": round(lang_res.confidence, 4),
            "is_mixed": lang_res.is_mixed,
            "pivot_en": pivot_en,
            "rewritten_query": rewritten_pivot if was_rewritten else None,
        }
        if sent_res is not None:
            user_meta["sentiment"] = sent_res.to_dict()

        asst_meta = {
            "target_lang": target_lang,
            "strategy": tone.strategy if tone else "standard",
            "handoff_suggested": bool(tone and tone.handoff_suggested),
        }

        router_resp = self.router.process(
            RouterRequest(
                conversation_id=req.conversation_id,
                query=req.query,
                image_path=req.image_path,
                pivot_query=rewritten_pivot,
                target_lang=gen_lang,
                tone=tone,
                user_metadata=user_meta,
                assistant_metadata=asst_meta,
                use_pivot_history=True,
            )
        )

        # --- 5. Output localization & escalation attachment -------------------------
        answer = router_resp.answer
        degraded = router_resp.degraded

        if (
            not router_resp.clarification_needed
            and tone is not None
            and tone.handoff_suggested
            and tone.handoff_message
            and tone.handoff_message not in answer
        ):
            answer = f"{answer}\n\n{tone.handoff_message}"

        if not router_resp.clarification_needed and target_lang != "en":
            need_translate = degraded or settings.multilingual.generation_mode == "pivot"
            if not need_translate and target_lang != "hinglish":
                out_lang = self.detector.detect(answer)
                if out_lang.primary != target_lang and out_lang.confidence >= 0.70:
                    need_translate = True
            if need_translate:
                translated_out, used_model = self.translator.from_pivot(
                    answer, target_lang, extra_protected=ml_state.active_entities
                )
                if used_model:
                    answer = translated_out
                elif target_lang != "hinglish":
                    degraded = True

        # --- 6. Persist conversation state ------------------------------------------
        if req.enable_multilingual and settings.multilingual.enabled:
            ml_state.lang_history = (ml_state.lang_history + [lang_res.primary])[-10:]
            if ml_state.active_entities:
                ml_state.active_topic = ml_state.active_entities[-1]

        meta_patch: dict = {"ml_state": ml_state.to_dict()}
        if trend is not None:
            meta_patch["sentiment"] = trend.to_dict()
        self.memory.update_conversation_metadata(req.conversation_id, meta_patch)

        return PipelineResponse(
            answer=answer,
            sources=router_resp.sources,
            clarification_needed=router_resp.clarification_needed,
            image_description=router_resp.image_description,
            degraded=degraded,
            sentiment=sent_res,
            trend=trend,
            tone=tone,
            handoff_suggested=bool(tone and tone.handoff_suggested),
            language=lang_res,
            target_lang=target_lang,
            pivot_query=pivot_en,
            rewritten_query=rewritten_pivot,
            was_rewritten=was_rewritten,
            active_entities=list(ml_state.active_entities),
            user_message_id=router_resp.user_message_id,
            assistant_message_id=router_resp.assistant_message_id,
        )


conversation_pipeline = ConversationPipeline()
