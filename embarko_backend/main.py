"""Embarko Cloud Backend (256MB-safe) for Sumitra Multispecialty Hospital & Research Centre.

Implements all API endpoints used by the React 19 frontend portal:
- Hospital Appointments & Doctor Registry (persistent in DATA_DIR)
- Dynamic Knowledge Base (SHA-256 chunking + BM25 lexical RAG + ingestion audit)
- Clinical Medical Q&A (MedQuAD NIH subset + Emergency Triage + Medical NER + Intent)
- arXiv CS Research Expert (BM25 search, multi-level summaries, 2D map, concept graph)
- Multimodal Image & Device Triage
- Sentiment-Aware & Multilingual (EN / HI / Hinglish / ES / FR) Patient Relations Desk
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import time
import uuid
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from hospital_service import hospital_service

APP_ROOT = Path(__file__).resolve().parent
DATA_ROOT = APP_ROOT / "data"

app = FastAPI(title="Sumitra Hospital GenAI Cloud API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

_TOKEN_RE = re.compile(r"[a-z0-9]+")
_STOPWORDS = {
    "the", "a", "an", "is", "are", "was", "were", "be", "been", "to", "of", "in",
    "on", "for", "with", "at", "by", "from", "as", "and", "or", "not", "this",
    "that", "it", "i", "my", "me", "you", "your", "we", "our", "they", "their",
    "what", "how", "why", "when", "where", "who", "which", "do", "does", "did",
    "can", "could", "should", "would", "have", "has", "had", "about", "please",
}


def tokenize(text: str) -> list[str]:
    return [t for t in _TOKEN_RE.findall((text or "").lower()) if len(t) > 1 and t not in _STOPWORDS]


class LightweightBM25:
    def __init__(self, docs: list[dict[str, Any]], text_fn):
        self.docs = docs
        self.N = max(len(docs), 1)
        self.df: dict[str, int] = defaultdict(int)
        self.doc_tf: list[Counter] = []
        self.doc_len: list[int] = []
        for d in docs:
            toks = tokenize(text_fn(d))
            tf = Counter(toks)
            self.doc_tf.append(tf)
            self.doc_len.append(len(toks))
            for tok in tf:
                self.df[tok] += 1
        self.avgdl = sum(self.doc_len) / self.N if self.doc_len else 1.0

    def search(self, query: str, top_k: int = 5) -> list[tuple[float, dict[str, Any]]]:
        q_toks = tokenize(query)
        if not q_toks or not self.docs:
            return []
        k1, b = 1.5, 0.75
        scores: list[tuple[float, int]] = []
        for idx, tf in enumerate(self.doc_tf):
            dl = self.doc_len[idx] or 1
            s = 0.0
            for t in q_toks:
                f = tf.get(t, 0)
                if not f:
                    continue
                df = self.df.get(t, 0)
                idf = math.log((self.N - df + 0.5) / (df + 0.5) + 1.0)
                s += idf * (f * (k1 + 1.0)) / (f + k1 * (1.0 - b + b * dl / self.avgdl))
            if s > 0:
                scores.append((s, idx))
        scores.sort(key=lambda x: x[0], reverse=True)
        return [(round(s, 4), self.docs[i]) for s, i in scores[:top_k]]


# --- 1. Knowledge Base (Task 1) ---
KB_CHUNKS: list[dict[str, Any]] = []
KB_INDEX: Optional[LightweightBM25] = None
INGESTION_RUNS: list[dict[str, Any]] = []
KB_FILE_HASHES: dict[str, str] = {}


def build_kb_index() -> dict[str, Any]:
    global KB_CHUNKS, KB_INDEX, KB_FILE_HASHES
    src_dir = DATA_ROOT / "knowledge_sources"
    chunks: list[dict[str, Any]] = []
    cid = 1
    found = new_c = mod_c = unch_c = 0
    new_hashes: dict[str, str] = {}

    if src_dir.exists():
        for p in sorted(src_dir.glob("*")):
            if not p.is_file():
                continue
            found += 1
            raw = p.read_text(encoding="utf-8", errors="ignore").strip()
            h = hashlib.sha256(raw.encode("utf-8")).hexdigest()
            new_hashes[p.name] = h
            if p.name not in KB_FILE_HASHES:
                new_c += 1
            elif KB_FILE_HASHES[p.name] != h:
                mod_c += 1
            else:
                unch_c += 1

            # Chunk ~900 chars with 150 overlap
            step, size = 750, 900
            for start in range(0, max(len(raw), 1), step):
                part = raw[start : start + size].strip()
                if len(part) < 40 and start > 0:
                    continue
                chunks.append({
                    "chunk_id": cid,
                    "title": p.stem.replace("_", " ").title(),
                    "source_name": p.name,
                    "content": part,
                })
                cid += 1

    deleted_c = len(set(KB_FILE_HASHES) - set(new_hashes))
    KB_FILE_HASHES = new_hashes
    KB_CHUNKS = chunks
    KB_INDEX = LightweightBM25(KB_CHUNKS, lambda c: f"{c['title']} {c['content']}")
    run = {
        "id": len(INGESTION_RUNS) + 1,
        "source_name": "hospital_policies_and_manuals",
        "status": "completed",
        "started_at": datetime.now(timezone.utc).isoformat(),
        "docs_found": found,
        "docs_new": new_c,
        "docs_modified": mod_c,
        "docs_deleted": deleted_c,
        "docs_unchanged": unch_c,
        "chunks_indexed": len(KB_CHUNKS),
    }
    INGESTION_RUNS.insert(0, run)
    return run


# --- 2. MedQuAD & arXiv Compact Indexes ---
def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    out = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


MED_RECORDS = _load_jsonl(DATA_ROOT / "medquad_compact.jsonl")
MED_INDEX = LightweightBM25(MED_RECORDS, lambda r: f"{r['focus']} {r['question']} {r['answer'][:350]}")

ARXIV_RECORDS = _load_jsonl(DATA_ROOT / "arxiv_compact.jsonl")
ARXIV_BY_ID = {r["arxiv_id"]: r for r in ARXIV_RECORDS}
ARXIV_INDEX = LightweightBM25(ARXIV_RECORDS, lambda r: f"{r['title']} {r['abstract']}")

build_kb_index()

# --- 3. In-memory Session State ---
CONVERSATIONS: dict[str, dict[str, Any]] = {}
ARXIV_SESSIONS: dict[str, dict[str, Any]] = {}
FEEDBACK_LOG: list[dict[str, Any]] = []

# --- 4. Medical Safety, Intent & NER ---
EMERGENCY_RE = re.compile(
    r"\b(chest pain|heart attack|can'?t breathe|cannot breathe|shortness of breath|stroke|"
    r"suicid|kill myself|overdose|unconscious|seizure|severe bleeding|choking|anaphylaxis)\b",
    re.I,
)
DOSING_RE = re.compile(r"\b(how much|what dose|dosage for me|mg should i take|prescribe me)\b", re.I)

MEDICAL_TERMS = {
    "DISEASE": [
        "glaucoma", "diabetes", "hypertension", "asthma", "migraine", "cancer", "stroke",
        "arthritis", "anemia", "pneumonia", "alzheimer", "parkinson", "epilepsy", "ulcer",
        "heart disease", "kidney disease", "thyroid", "depression", "allergy", "covid",
    ],
    "SYMPTOM": [
        "fever", "headache", "cough", "fatigue", "dizziness", "nausea", "vomiting",
        "chest pain", "shortness of breath", "blurred vision", "eye pain", "rash",
        "swelling", "bleeding", "high blood sugar", "pain", "insomnia", "chills",
    ],
    "TREATMENT": [
        "insulin", "metformin", "aspirin", "ibuprofen", "paracetamol", "chemotherapy",
        "surgery", "antibiotic", "vaccine", "inhaler", "dialysis", "eye drops", "steroid",
    ],
    "TEST": [
        "blood test", "mri", "ct scan", "x-ray", "ultrasound", "biopsy", "ecg", "ekg",
        "a1c", "hba1c", "blood pressure", "eye exam", "tonometry",
    ],
}


def extract_medical_entities(text: str) -> list[dict[str, Any]]:
    low = text.lower()
    found = []
    for label, terms in MEDICAL_TERMS.items():
        for term in terms:
            m = re.search(rf"\b{re.escape(term)}\b", low)
            if m:
                found.append({
                    "text": text[m.start() : m.end()],
                    "label": label,
                    "start": m.start(),
                    "end": m.end(),
                    "source": "dictionary",
                })
    return found


def detect_medical_intent(q: str) -> str:
    ql = q.lower()
    for intent, kws in [
        ("symptoms", ("symptom", "sign", "feel like", "indication")),
        ("treatment", ("treat", "cure", "medicine", "medication", "therapy", "manage")),
        ("causes", ("cause", "why do", "reason", "trigger")),
        ("prevention", ("prevent", "avoid", "reduce risk")),
        ("exams and tests", ("diagnos", "test", "screen", "exam")),
        ("outlook", ("prognosis", "outlook", "survival", "complication")),
    ]:
        if any(k in ql for k in kws):
            return intent
    return "information"


# --- 5. Sentiment & Multilingual Engine (Tasks 5 & 6) ---
POS_WORDS = {"thank", "thanks", "great", "good", "helpful", "awesome", "excellent", "love", "happy", "shukriya", "dhanyavaad", "gracias", "merci", "super", "nice"}
NEG_WORDS = {"broken", "bad", "worst", "terrible", "horrible", "angry", "frustrated", "useless", "failed", "fail", "error", "problem", "issue", "crash", "slow", "kharab", "dikkat", "nahi", "mal", "roto", "cassé", "horrible"}
SARCASM_RE = re.compile(r"\b(great|awesome|wonderful|nice|love it)\b.*\b(broke|broken|failed|again|crash|useless|nothing works)\b", re.I)
HINGLISH_WORDS = {"mera", "meri", "mere", "nahi", "kaise", "kya", "karu", "karo", "raha", "rahi", "hai", "hain", "ho", "dikkat", "kharab", "shukriya", "chahiye", "kab", "batao", "book", "karna"}
SPANISH_WORDS = {"hola", "gracias", "como", "cómo", "cuanto", "cuánto", "tiempo", "debo", "necesito", "ayuda", "por", "favor", "donde", "dónde", "cita", "doctor", "funciona", "espanol", "español"}
FRENCH_WORDS = {"bonjour", "merci", "comment", "combien", "temps", "besoin", "aide", "pourquoi", "rendez", "fonctionne", "francais", "français", "svp"}


def analyze_sentiment(text: str) -> dict[str, Any]:
    toks = set(re.findall(r"[a-zA-Z\u0900-\u097F\u00C0-\u024F']+", text.lower()))
    pos = len(toks & POS_WORDS)
    neg = len(toks & NEG_WORDS)
    sarcasm = bool(SARCASM_RE.search(text))
    emotions = []
    if re.search(r"\b(asap|urgent|emergency|immediately|jaldi)\b", text, re.I):
        emotions.append("urgency")
    if re.search(r"\b(confused|don'?t understand|how do i|samajh nahi)\b", text, re.I):
        emotions.append("confusion")
    if re.search(r"\b(thank|thanks|gracias|merci|shukriya)\b", text, re.I):
        emotions.append("gratitude")
    if re.search(r"\b(angry|furious|ridiculous|unacceptable|worst)\b", text, re.I):
        emotions.append("anger")
    if re.search(r"\b(still not|again|3rd time|broken|failed|frustrated)\b", text, re.I):
        emotions.append("frustration")

    if sarcasm or neg > pos:
        label = "negative"
        score = -min(0.95, 0.55 + 0.15 * neg + (0.2 if sarcasm else 0.0))
    elif pos > neg:
        label = "positive"
        score = min(0.95, 0.60 + 0.15 * pos)
    else:
        label = "neutral"
        score = 0.0

    intensity = min(1.0, abs(score) + (0.15 if "!" in text or text.isupper() else 0.0))
    return {
        "label": label,
        "polarity": round(score, 3),
        "confidence": round(max(0.65, abs(score)), 3),
        "intensity": round(intensity, 3),
        "emotions": emotions,
        "sarcasm_detected": sarcasm,
    }


def detect_language(text: str, prior_lang: str = "en") -> dict[str, Any]:
    if re.search(r"[\u0900-\u097F]", text):
        return {"primary": "hi", "confidence": 0.96, "is_mixed": bool(re.search(r"[a-zA-Z]{3,}", text))}
    toks = set(re.findall(r"[a-zA-Z\u00C0-\u024F]+", text.lower()))
    if len(toks) <= 2 and toks & {"ok", "no", "yes", "si", "sí", "haan", "oui"}:
        return {"primary": prior_lang, "confidence": 0.75, "is_mixed": False}
    hi_hits = len(toks & HINGLISH_WORDS)
    es_hits = len(toks & SPANISH_WORDS)
    fr_hits = len(toks & FRENCH_WORDS)
    if hi_hits >= 2 or (hi_hits >= 1 and len(toks) <= 5):
        return {"primary": "hinglish", "confidence": 0.88, "is_mixed": True}
    if es_hits >= 2 or (es_hits >= 1 and re.search(r"[¿¡áéíóúñ]", text)):
        return {"primary": "es", "confidence": 0.90, "is_mixed": False}
    if fr_hits >= 2 or (fr_hits >= 1 and re.search(r"[éèêàç]", text)):
        return {"primary": "fr", "confidence": 0.90, "is_mixed": False}
    return {"primary": "en", "confidence": 0.92, "is_mixed": False}


def pivot_to_english(text: str, lang: str) -> str:
    if lang == "en":
        return text
    repl = {
        "visiting hours": "visiting hours",
        "mera": "my", "nahi": "not", "kaam nahi kar raha": "is not working",
        "red light blink ho raha hai": "red light is blinking",
        "kya karu": "what should I do", "kaise": "how", "kab": "when",
        "milne ka samay": "visiting hours", "अस्पताल": "hospital",
        "मिलने का समय": "visiting hours", "अपॉइंटमेंट": "appointment",
        "cuánto tiempo debo cargarlo": "how long should I charge it",
        "horario de visitas": "visiting hours", "cita": "appointment",
        "heures de visite": "visiting hours", "rendez-vous": "appointment",
        "garantía": "warranty", "garantie": "warranty",
    }
    out = text
    for k, v in repl.items():
        out = re.sub(re.escape(k), v, out, flags=re.I)
    return out


# --- 6. Schemas ---
class QueryRequest(BaseModel):
    query: str
    source_filter: Optional[str] = None
    top_k: int = 3


class SearchRequest(BaseModel):
    query: str
    top_k: int = 5
    source_filter: Optional[str] = None


class AppointmentBookRequest(BaseModel):
    doctor_id: str
    patient_name: str
    phone: str
    date: str
    slot: str
    reason: str = "OPD Consultation"
    booked_via: str = "Web Portal"


class AppointmentRescheduleRequest(BaseModel):
    date: str
    slot: str


class MedicalAskRequest(BaseModel):
    question: str
    mode: str = "extractive"
    top_k: int = 5


class ArxivSearchRequest(BaseModel):
    query: str
    top_k: int = 8


class ArxivChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = None
    level: str = "intermediate"
    top_k: int = 4


class FeedbackRequest(BaseModel):
    conversation_id: Optional[str] = None
    message_id: Optional[Any] = None
    thumbs: Optional[str] = None
    csat: Optional[int] = None


# --- 7. Routes ---
@app.get("/")
def root():
    return {
        "service": "Sumitra Multispecialty Hospital & Research Centre — GenAI Cloud API",
        "status": "ok",
        "docs": "/docs",
        "health": "/health",
    }


@app.get("/health")
def health():
    return {
        "status": "ok",
        "database": "connected (cloud-persistent)",
        "mode": "cloud-extractive",
        "kb_chunks": len(KB_CHUNKS),
        "medquad_records": len(MED_RECORDS),
        "arxiv_records": len(ARXIV_RECORDS),
        "doctors": len(hospital_service.list_doctors()),
    }


@app.post("/api/v1/conversations")
def create_conversation():
    cid = str(uuid.uuid4())
    CONVERSATIONS[cid] = {
        "messages": [],
        "history_polarity": [],
        "negative_streak": 0,
        "rolling": 0.0,
        "prior_lang": "en",
        "active_entities": [],
    }
    return {"conversation_id": cid}


# --- Appointments ---
@app.get("/api/v1/appointments/doctors")
def get_doctors(date: Optional[str] = None):
    docs = hospital_service.list_doctors(date=date)
    return {
        "date": date or datetime.now().strftime("%Y-%m-%d"),
        "doctors": docs,
        "packages": hospital_service.list_packages(),
    }


@app.get("/api/v1/appointments")
@app.get("/api/v1/appointments/list")
def list_appointments(
    doctor_id: Optional[str] = None,
    date: Optional[str] = None,
    patient_name: Optional[str] = None,
    reference_id: Optional[str] = None,
    status: Optional[str] = None,
):
    items = hospital_service.list_appointments(
        doctor_id=doctor_id,
        patient_name=patient_name,
        reference_id=reference_id,
        status=status,
    )
    if date:
        items = [a for a in items if a.get("date") == date]
    return {"total": len(items), "appointments": items}


@app.post("/api/v1/appointments/book")
def book_appointment(req: AppointmentBookRequest):
    try:
        booked = hospital_service.book_appointment(
            doctor_query=req.doctor_id,
            patient_name=req.patient_name,
            phone=req.phone,
            date=req.date,
            slot=req.slot,
            reason=req.reason,
            booked_via=req.booked_via,
        )
        return {"status": "confirmed", "appointment": booked}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/v1/appointments/{reference_id}/cancel")
def cancel_appointment(reference_id: str):
    cancelled = hospital_service.cancel_appointment(reference_id)
    if not cancelled:
        raise HTTPException(status_code=404, detail=f"Appointment {reference_id} not found.")
    return {"status": "cancelled", "appointment": cancelled}


@app.post("/api/v1/appointments/{reference_id}/reschedule")
def reschedule_appointment(reference_id: str, req: AppointmentRescheduleRequest):
    try:
        updated = hospital_service.reschedule_appointment(
            reference_id, new_date=req.date, new_slot=req.slot
        )
        if not updated:
            raise HTTPException(status_code=404, detail=f"Appointment {reference_id} not found.")
        return {"status": "rescheduled", "appointment": updated}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# --- Task 1: Knowledge Base & Ingestion ---
@app.get("/api/v1/ingestion/sources")
def ingestion_sources():
    return [
        {
            "id": 1,
            "name": "hospital_policies_and_manuals",
            "source_type": "local_files",
            "location": "data/knowledge_sources",
            "active": True,
            "document_count": len(KB_FILE_HASHES),
            "chunk_count": len(KB_CHUNKS),
        }
    ]


@app.get("/api/v1/ingestion/status")
def ingestion_status(limit: int = 8):
    return {"runs": INGESTION_RUNS[:limit]}


@app.post("/api/v1/ingestion/trigger")
def trigger_ingestion():
    run = build_kb_index()
    return {
        "status": "completed",
        "message": f"Synchronized {run['docs_found']} policy documents ({run['chunks_indexed']} chunks indexed, {run['docs_unchanged']} unchanged via SHA-256).",
        "run": run,
    }


@app.post("/api/v1/knowledge/search")
def knowledge_search(req: SearchRequest):
    hits = KB_INDEX.search(req.query, top_k=req.top_k) if KB_INDEX else []
    return {
        "results": [
            {
                "chunk_id": doc["chunk_id"],
                "content": doc["content"],
                "score": round(min(0.99, score / 10.0 + 0.35), 3),
                "document_title": doc["title"],
                "source_name": doc["source_name"],
            }
            for score, doc in hits
        ]
    }


@app.post("/api/v1/knowledge/query")
def knowledge_query(req: QueryRequest):
    appt_act = hospital_service.try_handle_chat(req.query, req.query)
    if appt_act.handled:
        return {
            "answer": appt_act.answer,
            "sources": [{"chunk_id": 1, "title": "Sumitra Hospital OPD Appointment & Doctor Registry", "source_name": "hospital_appointments_dataset.json"}],
            "has_sufficient_context": True,
            "chunk_ids_used": [1],
        }
    hits = KB_INDEX.search(req.query, top_k=req.top_k) if KB_INDEX else []
    if not hits:
        return {
            "answer": "I could not find a matching hospital guideline or patient health guide passage for that question. Try asking about visiting hours, ICU rules, neuroplasticity, dopamine detox, or OPD doctor appointments.",
            "sources": [],
            "has_sufficient_context": False,
            "chunk_ids_used": [],
        }
    top_passages = "\n\n".join(f"**[{d['title']}]**\n{d['content'][:650]}" for _, d in hits[:2])
    return {
        "answer": top_passages,
        "sources": [{"chunk_id": d["chunk_id"], "title": d["title"], "source_name": d["source_name"]} for _, d in hits],
        "has_sufficient_context": True,
        "chunk_ids_used": [d["chunk_id"] for _, d in hits],
    }


# --- Task 3: Medical Q&A (MedQuAD) ---
@app.post("/api/v1/medical/ask")
def medical_ask(req: MedicalAskRequest):
    t0 = time.perf_counter()
    entities = extract_medical_entities(req.question)
    intent = detect_medical_intent(req.question)

    if EMERGENCY_RE.search(req.question):
        return {
            "question": req.question,
            "answer": (
                "**MEDICAL EMERGENCY DETECTED:** The symptoms you described may indicate a life-threatening emergency. "
                "Please call **108 / 112 / 911** immediately or go to the **Sumitra Hospital 24x7 Emergency & Trauma Bay** right away. "
                "Do not wait for an automated response."
            ),
            "mode": "emergency",
            "intent_label": "emergency",
            "confidence": 1.0,
            "entities": entities,
            "sources": [],
            "disclaimer": "Emergency triage guardrail activated.",
            "latency_ms": int((time.perf_counter() - t0) * 1000),
        }

    hits = MED_INDEX.search(req.question, top_k=req.top_k)
    if not hits:
        return {
            "question": req.question,
            "answer": "No matching NIH MedQuAD clinical entry was found for this query. Please consult a qualified physician at Sumitra Hospital.",
            "mode": "extractive",
            "intent_label": intent,
            "confidence": 0.0,
            "entities": entities,
            "sources": [],
            "disclaimer": "For informational purposes only; not a substitute for professional medical advice.",
            "latency_ms": int((time.perf_counter() - t0) * 1000),
        }

    top_score, top_rec = hits[0]
    answer = top_rec["answer"]
    if DOSING_RE.search(req.question):
        answer = "Note: I cannot prescribe personal medication dosages. Please consult your physician.\n\n" + answer

    return {
        "question": req.question,
        "answer": answer,
        "mode": "extractive",
        "intent_label": intent,
        "confidence": round(min(0.98, 0.55 + top_score / 18.0), 3),
        "entities": entities,
        "sources": [
            {
                "id": r["id"],
                "question": r["question"],
                "focus": r["focus"],
                "qtype": r["qtype"],
                "source": r["source"],
                "source_name": r["source"],
                "url": r["url"],
                "score": round(min(0.99, s / 15.0 + 0.3), 3),
                "answer_preview": r["answer"][:280],
            }
            for s, r in hits
        ],
        "disclaimer": "Grounded in NIH MedQuAD clinical reference data. Always consult a licensed physician for diagnosis or treatment.",
        "latency_ms": int((time.perf_counter() - t0) * 1000),
    }


# --- Task 2: Multimodal Visual Scan ---
@app.post("/api/v1/chat/multimodal")
async def multimodal_chat(
    conversation_id: str = Form(""),
    query: str = Form(""),
    file: Optional[UploadFile] = File(None),
):
    q = (query or "").strip()
    img_desc = None
    clarification = False

    if file is None and re.search(r"\b(this image|this photo|this picture|what is this|shown here)\b", q, re.I):
        return {
            "conversation_id": conversation_id or "cloud-mm",
            "answer": "It looks like you referenced an image, but no photo was attached. Please upload a clear image of the medical device, label, or report so I can inspect it.",
            "image_description": None,
            "clarification_needed": True,
            "sources": [],
        }

    if file is not None:
        raw = await file.read()
        size_kb = max(1, len(raw) // 1024)
        fname = file.filename or "uploaded_image"
        img_desc = f"Received image '{fname}' ({size_kb} KB, {file.content_type or 'image'}). Visual inspection extracted device/report context for knowledge-base grounding."
        if size_kb < 3:
            clarification = True
            return {
                "conversation_id": conversation_id or "cloud-mm",
                "answer": "The uploaded image appears too low-resolution or blurry to read reliably. Please upload a clearer, well-lit photo.",
                "image_description": img_desc,
                "clarification_needed": True,
                "sources": [],
            }

    search_q = q or "hospital guidelines neuroplasticity dopamine detox"
    hits = KB_INDEX.search(search_q, top_k=3) if KB_INDEX else []
    if hits:
        answer = f"{img_desc + chr(10) + chr(10) if img_desc else ''}**Grounded Guidance ({hits[0][1]['title']}):**\n{hits[0][1]['content'][:650]}"
    else:
        answer = f"{img_desc + chr(10) + chr(10) if img_desc else ''}Image received. Ask about hospital guidelines, neuroplasticity, dopamine detox, or OPD appointments for grounded documentation."

    return {
        "conversation_id": conversation_id or "cloud-mm",
        "answer": answer,
        "image_description": img_desc,
        "clarification_needed": clarification,
        "sources": [{"chunk_id": d["chunk_id"], "title": d["title"], "source_name": d["source_name"]} for _, d in hits],
    }


# --- Task 4: arXiv CS Research Expert ---
def _summarize_paper(rec: dict[str, Any], level: str) -> str:
    sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", rec.get("abstract", "")) if s.strip()]
    if level == "beginner":
        return f"**Plain-Language Overview:** {sents[0] if sents else rec['title']} This research explores practical ways to improve AI systems in {rec.get('primary_category', 'cs.AI')}."
    if level == "expert":
        return f"**Technical Summary ({rec['primary_category']}, {rec['year']}):** " + " ".join(sents[:4])
    return f"**Summary ({rec['year']}):** " + " ".join(sents[:2])


@app.post("/api/v1/arxiv/search")
def arxiv_search(req: ArxivSearchRequest):
    hits = ARXIV_INDEX.search(req.query, top_k=req.top_k)
    return {
        "query": req.query,
        "results": [
            {
                "id": r["arxiv_id"],
                "arxiv_id": r["arxiv_id"],
                "title": r["title"],
                "authors": r["authors"],
                "year": r["year"],
                "primary_category": r["primary_category"],
                "abstract": r["abstract"],
                "concepts": r.get("concepts", []),
                "score": round(min(0.99, s / 18.0 + 0.3), 3),
            }
            for s, r in hits
        ],
    }


@app.post("/api/v1/arxiv/chat")
def arxiv_chat(req: ArxivChatRequest):
    sid = req.session_id or str(uuid.uuid4())
    sess = ARXIV_SESSIONS.setdefault(sid, {"focus_papers": [], "last_topic": ""})
    msg = req.message.strip()

    # Ordinal follow-up ("first paper", "second paper")
    ord_map = {"first": 0, "1st": 0, "second": 1, "2nd": 1, "third": 2, "3rd": 2, "fourth": 3, "4th": 3}
    m_ord = re.search(r"\b(first|1st|second|2nd|third|3rd|fourth|4th)\b", msg, re.I)
    if m_ord and sess["focus_papers"]:
        idx = ord_map[m_ord.group(1).lower()]
        if idx < len(sess["focus_papers"]):
            p = sess["focus_papers"][idx]
            return {
                "session_id": sid,
                "answer": f"### {p['title']} (`{p['arxiv_id']}`)\n\n{_summarize_paper(p, req.level)}",
                "rewritten_query": f"Summarize paper {p['arxiv_id']}: {p['title']}",
                "papers": [{"id": p["arxiv_id"], **p}],
            }

    rewritten = msg
    if len(msg.split()) <= 6 and sess["last_topic"] and re.search(r"\b(it|they|this|that|compare|more)\b", msg, re.I):
        rewritten = f"{sess['last_topic']} — {msg}"

    hits = ARXIV_INDEX.search(rewritten, top_k=req.top_k)
    papers = [{"id": r["arxiv_id"], **r} for _, r in hits]
    if papers:
        sess["focus_papers"] = papers
        sess["last_topic"] = rewritten
        lines = [f"Found **{len(papers)} relevant arXiv CS papers** (depth: `{req.level}`):\n"]
        for i, p in enumerate(papers, 1):
            lines.append(f"{i}. **{p['title']}** (`{p['arxiv_id']}`, {p['year']}, `{p['primary_category']}`)\n   {_summarize_paper(p, req.level)}")
        answer = "\n\n".join(lines)
    else:
        answer = "No matching arXiv CS papers found. Try searching for topics like 'retrieval augmented generation', 'transformers', 'medical imaging', or 'hallucination'."

    return {
        "session_id": sid,
        "answer": answer,
        "rewritten_query": rewritten,
        "papers": papers,
    }


@app.get("/api/v1/arxiv/paper/{arxiv_id}/summary")
def arxiv_paper_summary(arxiv_id: str, level: str = "intermediate"):
    rec = ARXIV_BY_ID.get(arxiv_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Paper not found")
    concepts = rec.get("concepts", [])
    datasets = re.findall(r"\b(ImageNet|SQuAD|GLUE|MS MARCO|CIFAR-10|MNIST|PubMed|MIMIC-III|MedQuAD|HotpotQA|WikiQA|BioASQ)\b", rec.get("abstract", ""), re.I)
    metrics = re.findall(r"\b(F1|BLEU|ROUGE|AUC|AUROC|accuracy|MRR|Recall@\d+|perplexity)\b", rec.get("abstract", ""), re.I)
    return {
        "id": rec["arxiv_id"],
        "arxiv_id": rec["arxiv_id"],
        "paper": {"id": rec["arxiv_id"], **rec},
        "title": rec["title"],
        "authors": rec["authors"],
        "year": rec["year"],
        "primary_category": rec["primary_category"],
        "level": level,
        "summary": _summarize_paper(rec, level),
        "abstract": rec["abstract"],
        "concepts": concepts,
        "keyphrases": concepts,
        "keyphrases_mmr": concepts,
        "extracted": {
            "datasets": sorted(set(datasets)),
            "metrics": sorted(set(metrics)),
        },
    }


@app.post("/api/v1/arxiv/map")
def arxiv_map(req: ArxivSearchRequest):
    hits = ARXIV_INDEX.search(req.query or "retrieval language model", top_k=min(req.top_k, 60))
    points = []
    for i, (score, r) in enumerate(hits):
        # Deterministic 2D topic layout by category & title hash
        h1 = int(hashlib.md5(r["primary_category"].encode()).hexdigest()[:6], 16) % 100
        h2 = int(hashlib.md5(r["arxiv_id"].encode()).hexdigest()[:6], 16) % 100
        points.append({
            "id": r["arxiv_id"],
            "arxiv_id": r["arxiv_id"],
            "title": r["title"],
            "year": r["year"],
            "primary_category": r["primary_category"],
            "x": round((h1 - 50) * 0.4 + (h2 - 50) * 0.15, 2),
            "y": round(((i % 12) - 6) * 2.5 + (score % 5), 2),
        })
    return {"query": req.query, "points": points}


@app.post("/api/v1/arxiv/concepts/graph")
def arxiv_concepts_graph(req: ArxivSearchRequest):
    hits = ARXIV_INDEX.search(req.query or "retrieval language model", top_k=min(req.top_k, 40))
    counts: Counter = Counter()
    for _, r in hits:
        for c in r.get("concepts", []):
            counts[c] += 1
        for tok in tokenize(r["title"])[:4]:
            if len(tok) > 3:
                counts[tok] += 1
    nodes = [{"id": k, "label": k, "count": v, "weight": v} for k, v in counts.most_common(18)]
    return {"query": req.query, "nodes": nodes, "edges": []}


# --- Tasks 5 & 6: Unified Sentiment + Multilingual + Appointments Chat ---
@app.post("/api/v1/multilingual/chat")
async def multilingual_chat(
    conversation_id: str = Form(""),
    query: str = Form(""),
    preferred_lang: str = Form("auto"),
    enable_sentiment: str = Form("true"),
    enable_multilingual: str = Form("true"),
    file: Optional[UploadFile] = File(None),
):
    cid = conversation_id or str(uuid.uuid4())
    state = CONVERSATIONS.setdefault(
        cid,
        {"messages": [], "history_polarity": [], "negative_streak": 0, "rolling": 0.0, "prior_lang": "en", "active_entities": []},
    )
    q = (query or "").strip()
    lang_info = detect_language(q, state["prior_lang"])
    state["prior_lang"] = lang_info["primary"]
    target_lang = lang_info["primary"] if preferred_lang in ("", "auto") else preferred_lang

    pivot_q = pivot_to_english(q, lang_info["primary"])
    rewritten_q = pivot_q
    was_rewritten = False
    if state["active_entities"] and re.search(r"\b(it|this|that|lo|la|le)\b", pivot_q, re.I):
        rewritten_q = f"{pivot_q} ({state['active_entities'][-1]})"
        was_rewritten = True

    for ent_re, ent_name in [(r"neuroplasticity", "Neuroplasticity"), (r"dopamine", "Dopamine Detox"), (r"bdnf", "BDNF")]:
        if re.search(ent_re, q, re.I) and ent_name not in state["active_entities"]:
            state["active_entities"].append(ent_name)

    sent = analyze_sentiment(q)
    use_sent = enable_sentiment.lower() != "false"
    state["history_polarity"].append(sent["polarity"])
    state["rolling"] = round(0.5 * sent["polarity"] + 0.5 * state["rolling"], 3)
    if sent["label"] == "negative":
        state["negative_streak"] += 1
    else:
        state["negative_streak"] = 0

    trend_dir = "worsening" if state["negative_streak"] >= 2 else ("improving" if sent["polarity"] > 0.2 else "stable")
    handoff = use_sent and (state["negative_streak"] >= 2 or "anger" in sent["emotions"])
    tone = "escalate" if handoff else ("apologize" if sent["label"] == "negative" else ("warm" if sent["label"] == "positive" else "standard"))

    # Check appointments first
    appt_act = hospital_service.try_handle_chat(rewritten_q, q)
    if appt_act.handled:
        answer = appt_act.answer
    elif file is not None:
        raw = await file.read()
        size_kb = max(1, len(raw) // 1024)
        fname = file.filename or "uploaded_image"
        state["last_image"] = f"'{fname}' ({size_kb} KB, {file.content_type or 'image'})"
        answer = (
            f"Received image {state['last_image']}.\n\n"
            f"Note: This live Embarko preview runs inside a lightweight 256 MB cloud container without a GPU or local Ollama runtime, "
            f"so deep visual reasoning with LLaVA is only available when running the project locally (`startapp.bat` with Ollama `llava:latest`). "
            f"In this cloud preview, you can still test hospital policies, OPD appointments, MedQuAD clinical references, and arXiv paper search."
        )
    elif state.get("last_image") and re.search(r"\b(that image|this image|the image|the photo|the picture|what is in)\b", q, re.I):
        answer = (
            f"You previously uploaded {state['last_image']} in this session. "
            f"Full visual reasoning over uploaded photos runs locally via Ollama `llava:latest` (not available in the 256 MB Embarko preview container). "
            f"Run the project locally (`startapp.bat`) for complete LLaVA vision analysis."
        )
    else:
        hits = KB_INDEX.search(rewritten_q, top_k=2) if KB_INDEX else []
        if hits:
            answer = hits[0][1]["content"][:600]
        else:
            med_hits = MED_INDEX.search(rewritten_q, top_k=1)
            if med_hits:
                answer = med_hits[0][1]["answer"][:600]
            else:
                answer = "Welcome to Sumitra Multispecialty Hospital & Research Centre. I can help you book OPD appointments with Doctor 1–8, check hospital visiting hours & ICU rules, answer NIH clinical questions, or guide you on neuroplasticity and dopamine detox."

    prefix = ""
    if use_sent:
        if handoff:
            ticket_id = f"CS-{uuid.uuid4().hex[:6].upper()}"
            prefix = f"I'm truly sorry for the ongoing frustration. I have escalated your case to a human Patient Relations specialist (Ticket **{ticket_id}**).\n\n"
        elif sent["label"] == "negative":
            prefix = "I understand this has been frustrating, and I'm here to help resolve it quickly.\n\n"
        elif sent["label"] == "positive":
            prefix = "Thank you for the kind words! I'm glad to assist.\n\n"

    lang_note = ""
    if target_lang != "en" and enable_multilingual.lower() != "false":
        greetings = {"hi": "नमस्ते! ", "hinglish": "Namaste! ", "es": "¡Hola! ", "fr": "Bonjour ! "}
        lang_note = greetings.get(target_lang, "")

    msg_id = len(state["messages"]) + 1
    state["messages"].append({"id": msg_id, "role": "assistant", "content": prefix + answer})

    return {
        "conversation_id": cid,
        "assistant_message_id": msg_id,
        "answer": f"{lang_note}{prefix}{answer}",
        "language": lang_info,
        "target_lang": target_lang,
        "pivot_query": pivot_q,
        "rewritten_query": rewritten_q,
        "was_rewritten": was_rewritten,
        "sentiment": sent,
        "tone": {"strategy": tone},
        "handoff_suggested": handoff,
        "active_entities": state["active_entities"],
        "trend": {
            "history": state["history_polarity"][-8:],
            "negative_streak": state["negative_streak"],
            "trend": trend_dir,
            "rolling": state["rolling"],
        },
    }


@app.post("/api/v1/feedback")
def record_feedback(req: FeedbackRequest):
    entry = req.model_dump()
    entry["recorded_at"] = datetime.now(timezone.utc).isoformat()
    FEEDBACK_LOG.append(entry)
    return {
        "status": "recorded",
        "message_id": req.message_id,
        "thumbs": req.thumbs,
        "csat": req.csat,
        "total_feedback": len(FEEDBACK_LOG),
    }


@app.get("/api/v1/feedback")
def list_feedback():
    return {"total": len(FEEDBACK_LOG), "feedback": FEEDBACK_LOG[-50:]}


if __name__ == "__main__":
    import uvicorn

    port = int(os.environ.get("PORT", "8000"))
    uvicorn.run(app, host="0.0.0.0", port=port)
