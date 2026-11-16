"""Basic medical Named-Entity Recognition (Task 3 requirement).

Hybrid of two complementary approaches:

1. **Dictionary (gazetteer) matcher** - built automatically from MedQuAD's own
   Focus + Synonym fields (~29k terms) whose label comes from the UMLS semantic
   type annotations in the XML, plus a hand-curated list of everyday lay terms
   ("headache", "chemo"...). Longest-match, O(n) per sentence, fully explainable.

2. **Transformer token-classifier** - `d4data/biomedical-ner-all` (DistilBERT
   fine-tuned on the MACCROBAT clinical case corpus). Catches entities that are
   not in the dictionary and handles context ("cold" the disease vs the weather).

Spans from both are merged (longest span wins; agreement is recorded).
Labels: DISEASE, SYMPTOM, TREATMENT, TEST.
"""
import json
import logging
import os
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Optional

from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS

logger = logging.getLogger(__name__)

NER_MODEL = os.getenv("MEDICAL_NER_MODEL", "d4data/biomedical-ner-all")
LABELS = ("DISEASE", "SYMPTOM", "TREATMENT", "TEST")

MODEL_LABEL_MAP = {
    "Disease_disorder": "DISEASE",
    "Sign_symptom": "SYMPTOM",
    "Medication": "TREATMENT",
    "Therapeutic_procedure": "TREATMENT",
    "Diagnostic_procedure": "TEST",
    "Lab_value": None,
}

# Everyday wording that patients use but NIH topic titles rarely contain (comma separated phrases).
CURATED = {
    "SYMPTOM": """fever, headache, migraine, cough, coughing, sore throat, runny nose, sneezing, fatigue, tiredness,
        weakness, dizziness, nausea, vomiting, diarrhea, diarrhoea, constipation, chest pain, abdominal pain,
        stomach ache, stomachache, back pain, joint pain, muscle pain, pain, itching, rash, swelling, bloating,
        shortness of breath, breathlessness, wheezing, palpitations, chills, night sweats, sweating, weight loss,
        weight gain, loss of appetite, blurred vision, blurry vision, double vision, numbness, tingling, seizure,
        fainting, confusion, memory loss, insomnia, anxiety, bleeding, bruising, jaundice, frequent urination,
        painful urination, excessive thirst, hair loss, dry mouth, dry skin, hoarseness, hearing loss,
        ringing in the ears, tremor, stiffness, cramps, cramping, heartburn, indigestion, lump, stiff neck,
        high temperature, difficulty swallowing, difficulty breathing, hives, redness, inflammation,
        burning sensation, muscle weakness, sore muscles, high blood sugar, low blood sugar""",
    "TREATMENT": """chemotherapy, chemo, radiation therapy, radiotherapy, surgery, immunotherapy, insulin, antibiotic,
        antiviral, vaccine, vaccination, physical therapy, physiotherapy, dialysis, transplant,
        bone marrow transplant, stem cell transplant, ibuprofen, paracetamol, acetaminophen, aspirin, metformin,
        statin, steroid, corticosteroid, antidepressant, painkiller, pain reliever, inhaler, antihistamine,
        hormone therapy, targeted therapy, blood transfusion, medication, medicine, speech therapy,
        occupational therapy, counseling, psychotherapy, cognitive behavioral therapy, lifestyle changes,
        oxygen therapy, beta blocker, ace inhibitor, diuretic, anticoagulant, blood thinner, levodopa""",
    "TEST": """blood test, mri, ct scan, cat scan, x-ray, ultrasound, biopsy, mammogram, colonoscopy, endoscopy,
        ecg, ekg, electrocardiogram, eeg, urine test, urinalysis, genetic testing, genetic test, pet scan,
        spinal tap, lumbar puncture, blood pressure test, glucose test, a1c test, complete blood count, cbc,
        physical exam, echocardiogram, pap test, pap smear, skin test, allergy test""",
}

# Ambiguous dictionary entries (from the auto-built gazetteer) we never want to tag.
BLOCKLIST = {"all", "can", "cat", "aids", "her", "cold", "lead", "iron", "gas", "map", "met",
             "fish", "rest", "diet", "help", "care", "living", "may", "will", "set", "cut", "fit", "plan",
             "type", "early", "his", "she", "who", "how", "what", "why", "cancer", "disease", "syndrome",
             "information", "treatment", "symptoms", "causes", "risk", "test", "tests", "therapy", "normal",
             "growth", "stress", "sleep", "exercise", "smoking", "pregnancy", "aging", "tired", "dizzy"}

_TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9'\-]*")
MAX_NGRAM = 8


@dataclass
class Entity:
    text: str
    label: str
    start: int
    end: int
    source: str          # "dictionary" | "model" | "dictionary+model"
    score: float = 1.0

    def to_dict(self) -> dict:
        return asdict(self)


def _norm(term: str) -> str:
    return " ".join(t.lower() for t in _TOKEN.findall(term))


class MedicalNER:
    def __init__(self, gazetteer_path: Optional[str | Path] = None, use_model: bool = True):
        self.lexicon: dict[str, str] = {}       # normalised lower-case term -> label
        self.acronyms: dict[str, str] = {}      # case-sensitive short upper-case terms
        self.use_model = use_model and os.getenv("MEDICAL_NER_DISABLE_MODEL", "0") != "1"
        self._pipe = None
        self._pipe_failed = False
        for label, phrases in CURATED.items():   # curated first = highest priority
            for phrase in phrases.split(","):
                if phrase.strip():
                    self.lexicon[_norm(phrase)] = label
        if gazetteer_path and Path(gazetteer_path).exists():
            self.load_gazetteer(gazetteer_path)

    # ---------------------------------------------------------- dictionary

    def add_term(self, term: str, label: str) -> None:
        term = term.strip()
        if not term or label not in LABELS:
            return
        if term.isupper() and len(term) <= 6:
            self.acronyms.setdefault(term, label)
            return
        key = _norm(term)
        if len(key) < 4 or key in BLOCKLIST or key in ENGLISH_STOP_WORDS:
            return
        self.lexicon.setdefault(key, label)

    def load_gazetteer(self, path: str | Path) -> None:
        for item in json.loads(Path(path).read_text(encoding="utf-8")):
            self.add_term(item["term"], item["label"])
        logger.info("NER dictionary: %d terms, %d acronyms", len(self.lexicon), len(self.acronyms))

    def dictionary_entities(self, text: str) -> list[Entity]:
        tokens = [(m.group(), m.start(), m.end()) for m in _TOKEN.finditer(text)]
        lowered = [t[0].lower() for t in tokens]
        out, i = [], 0
        while i < len(tokens):
            match = None
            for n in range(min(MAX_NGRAM, len(tokens) - i), 0, -1):
                key = " ".join(lowered[i:i + n])
                label = self.lexicon.get(key)
                if label is None and n == 1 and key.endswith("s"):
                    label = self.lexicon.get(key[:-1])        # naive plural
                if label is None and n == 1:
                    label = self.acronyms.get(tokens[i][0])   # case-sensitive acronym
                if label:
                    match = (n, label)
                    break
            if match:
                n, label = match
                s, e = tokens[i][1], tokens[i + n - 1][2]
                out.append(Entity(text[s:e], label, s, e, "dictionary"))
                i += n
            else:
                i += 1
        return out

    # --------------------------------------------------------------- model
    def _load_pipe(self):
        if self._pipe is None and not self._pipe_failed and self.use_model:
            try:
                from transformers import pipeline
                self._pipe = pipeline("token-classification", model=NER_MODEL, aggregation_strategy="max")
                logger.info("Loaded NER model %s", NER_MODEL)
            except Exception as e:
                logger.warning("NER model unavailable (%s) - dictionary only.", e)
                self._pipe_failed = True
        return self._pipe

    @property
    def model_available(self) -> bool:
        return self._load_pipe() is not None

    def model_entities(self, text: str) -> list[Entity]:
        pipe = self._load_pipe()
        if pipe is None or not text.strip():
            return []
        out = []
        for e in pipe(text[:2000]):
            label = MODEL_LABEL_MAP.get(e.get("entity_group"))
            if not label or float(e["score"]) < 0.45:
                continue
            s, en = int(e["start"]), int(e["end"])
            # expand to whole words (word-piece boundaries can cut words)
            while s > 0 and text[s - 1].isalnum():
                s -= 1
            while en < len(text) and text[en].isalnum():
                en += 1
            span = text[s:en].strip()
            if len(span) < 3 or span.lower() in ENGLISH_STOP_WORDS:
                continue
            out.append(Entity(span, label, s, en, "model", round(float(e["score"]), 3)))
        return out

    # --------------------------------------------------------------- merge
    def extract(self, text: str) -> list[Entity]:
        candidates = self.dictionary_entities(text) + self.model_entities(text)
        candidates.sort(key=lambda e: (e.start, -(e.end - e.start)))
        merged: list[Entity] = []
        for ent in candidates:
            clash = next((m for m in merged if ent.start < m.end and m.start < ent.end), None)
            if clash is None:
                merged.append(ent)
                continue
            if ent.source != clash.source and (ent.start, ent.end) == (clash.start, clash.end):
                clash.source = "dictionary+model"
                if clash.label != ent.label and ent.source == "dictionary":
                    clash.label = ent.label        # curated/UMLS label beats model on exact match
            elif (ent.end - ent.start) > (clash.end - clash.start):
                merged[merged.index(clash)] = ent
        merged.sort(key=lambda e: e.start)
        return merged

    @staticmethod
    def group(entities: list[Entity]) -> dict[str, list[str]]:
        out: dict[str, list[str]] = {label: [] for label in LABELS}
        for e in entities:
            if e.text.lower() not in (x.lower() for x in out[e.label]):
                out[e.label].append(e.text)
        return out

