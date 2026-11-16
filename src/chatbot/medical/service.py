"""Task 3 orchestration: safety -> NER -> intent -> hybrid retrieval -> answer.

Answer modes
- extractive (default): return the best-matching MedQuAD answer verbatim. Safest
  for medicine: zero hallucination, the text is written by NIH experts.
- generative: Ollama LLM writes a short answer strictly from the top answers,
  with [n] citations. Falls back to extractive if the LLM is unavailable.
"""
import logging
import threading
import time
from dataclasses import dataclass, field
from typing import Optional

from chatbot.domains.hybrid_index import Hit, HybridIndex
from chatbot.domains.llm import llm
from chatbot.domains.paths import MEDICAL_MIN_CONFIDENCE, MEDQUAD_GAZETTEER, MEDQUAD_INDEX_DIR
from chatbot.medical.intent import QTYPE_LABELS, detect_intent
from chatbot.medical.ner import MedicalNER
from chatbot.medical.safety import (DISCLAIMER, EMERGENCY_MESSAGE, PERSONAL_ADVICE_NOTE, check_safety)

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "You are a careful medical information assistant. Answer ONLY using the numbered NIH passages provided. "
    "Cite passages like [1], [2]. Use plain language a patient understands, short paragraphs or bullet points. "
    "If the passages do not answer the question, say so. Never diagnose, never give personal dosing, "
    "never invent facts."
)


def record_text(r: dict) -> str:
    return f"{r['question']}\n{r['focus']}\n{r['answer']}"


def embed_text(r: dict) -> str:
    # Question + start of answer: questions are what users' queries resemble most.
    return f"{r['question']} {r['focus']}. {r['answer'][:600]}"


def rerank_text(r: dict) -> str:
    return f"{r['question']} {r['answer'][:1200]}"


@dataclass
class MedicalAnswer:
    answer: str
    mode: str                         # extractive | generative | emergency | no_answer
    intent: str
    intent_label: str
    intent_confidence: float
    entities: list[dict]
    entity_groups: dict
    sources: list[dict]
    confidence: float
    disclaimer: str = DISCLAIMER
    safety_flags: list[str] = field(default_factory=list)
    latency_ms: int = 0
    related_questions: list[str] = field(default_factory=list)


class MedicalQABot:
    def __init__(self, index_dir=MEDQUAD_INDEX_DIR, gazetteer=MEDQUAD_GAZETTEER):
        self.index = HybridIndex(index_dir)
        self.gazetteer_path = gazetteer
        self.ner: Optional[MedicalNER] = None
        self._lock = threading.Lock()
        self._focus_lookup: dict[str, list[int]] = {}

    @property
    def ready(self) -> bool:
        return self.ner is not None and bool(self.index.records)

    def load(self) -> "MedicalQABot":
        with self._lock:
            if self.ready:
                return self
            self.index.load()
            self.ner = MedicalNER(self.gazetteer_path)
            for i, r in enumerate(self.index.records):
                for name in [r.get("focus", ""), *r.get("synonyms", [])]:
                    if name and isinstance(name, str) and name.strip():
                        self._focus_lookup.setdefault(name.strip().lower(), []).append(i)
        return self

    def stats(self) -> dict:
        from collections import Counter
        recs = self.index.records
        return {
            "qa_pairs": len(recs),
            "topics": len({r["focus"] for r in recs}),
            "by_source": dict(Counter(r["source_name"] for r in recs).most_common()),
            "by_qtype": dict(Counter(r["qtype"] for r in recs).most_common()),
            "manifest": self.index.manifest,
            "ner_terms": len(self.ner.lexicon) if self.ner else 0,
        }

    # ------------------------------------------------------------------
    def ask(self, question: str, mode: str = "extractive", top_k: int = 5,
            qtype_filter: Optional[str] = None, source_filter: Optional[str] = None) -> MedicalAnswer:
        t0 = time.time()
        self.load()
        question = question.strip()
        safety = check_safety(question)
        entities = self.ner.extract(question)
        groups = MedicalNER.group(entities)
        intent, intent_conf, _ = detect_intent(question)

        def result(**kw):
            base = dict(intent=intent, intent_label=QTYPE_LABELS.get(intent, intent), intent_confidence=intent_conf,
                        entities=[e.to_dict() for e in entities], entity_groups=groups, safety_flags=safety.matched)
            base.update(kw)
            base["latency_ms"] = int((time.time() - t0) * 1000)
            return MedicalAnswer(**base)

        if safety.is_emergency:
            return result(answer=EMERGENCY_MESSAGE, mode="emergency", sources=[], confidence=1.0)

        # Metadata filters (pre-filter inside FAISS + BM25)
        allowed = None
        if qtype_filter or source_filter:
            allowed = self.index.mask(lambda r: (not qtype_filter or r["qtype"] == qtype_filter)
                                      and (not source_filter or r["source"] == source_filter))

        # Entity / intent boosts: prefer passages about the entity and of the asked type.
        entity_names = {e.text.lower() for e in entities if e.label in ("DISEASE", "TREATMENT", "SYMPTOM")}
        focus_ids = {i for n in entity_names for i in self._focus_lookup.get(n, [])}

        def boost(h: Hit) -> float:
            b = 1.0
            if intent_conf >= 0.6 and h.record["qtype"] == intent:
                b *= 1.6
            if h.idx in focus_ids:
                b *= 1.5
            return b

        hits = self.index.search(question, top_k=top_k, allowed=allowed, rerank_text_fn=rerank_text, boost_fn=boost)
        if not hits or hits[0].confidence < MEDICAL_MIN_CONFIDENCE:
            return result(
                answer=("I couldn't find a reliable answer to that in the NIH MedQuAD knowledge base. "
                        "Try rephrasing with the condition name (e.g. *'What are the symptoms of glaucoma?'*), "
                        "or consult a healthcare professional."),
                mode="no_answer", sources=[self._source(h) for h in hits[:3]],
                confidence=hits[0].confidence if hits else 0.0)

        best = hits[0]
        answer, used_mode = None, "extractive"
        if mode == "generative":
            answer = self._generate(question, hits[:3])
            used_mode = "generative" if answer else "extractive"
        if not answer:
            answer = f"**{best.record['question']}**\n\n{best.record['answer']}"
        if safety.needs_personal_caution:
            answer = f"> {PERSONAL_ADVICE_NOTE}\n\n{answer}"

        related = []
        for h in hits[1:]:
            if h.record["question"] not in related and h.record["question"] != best.record["question"]:
                related.append(h.record["question"])
        return result(answer=answer, mode=used_mode, sources=[self._source(h) for h in hits],
                      confidence=round(best.confidence, 3), related_questions=related[:4])

    def _generate(self, question: str, hits: list[Hit]) -> Optional[str]:
        ctx = "\n\n".join(f"[{i + 1}] ({h.record['source_name']}) Q: {h.record['question']}\nA: {h.record['answer'][:1500]}"
                          for i, h in enumerate(hits))
        prompt = f"NIH passages:\n{ctx}\n\nPatient question: {question}\n\nAnswer (with [n] citations):"
        return llm.generate(prompt, system=SYSTEM_PROMPT, max_tokens=350)

    @staticmethod
    def _source(h: Hit) -> dict:
        r = h.record
        return {
            "id": r["id"], "question": r["question"], "focus": r["focus"], "qtype": r["qtype"],
            "source": r["source"], "source_name": r["source_name"], "url": r["url"],
            "answer_preview": r["answer"][:400], "confidence": round(h.confidence, 3),
            "dense_score": round(h.dense_score, 3), "bm25_score": round(h.bm25_score, 2),
            "dense_rank": h.dense_rank, "bm25_rank": h.bm25_rank,
        }


medical_bot = MedicalQABot()
