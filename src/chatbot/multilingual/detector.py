"""Task 6 - Language identification with script, Hinglish, and conversation-prior support.

Handles:
1. Devanagari script detection -> Hindi (`hi`).
2. Romanized Hindi (Hinglish) detection via curated function-word lexicon.
3. `lingua-language-detector` restricted to EN/HI/ES/FR/DE (gracefully falls back to
   character/stopword heuristics when `lingua` is not installed).
4. Mixed-language / code-switched input detection (`is_mixed=True` when >= 2 languages
   each cover >= 20% of tokens).
5. Conversation prior weighting for short or language-ambiguous utterances
   ("ok", "no", "si", "pain", model codes).
"""
from __future__ import annotations

import logging
import re
import threading
from collections import Counter
from dataclasses import asdict, dataclass, field

logger = logging.getLogger(__name__)

SUPPORTED = ("en", "hi", "es", "fr")
_DEVANAGARI = re.compile(r"[\u0900-\u097F]")
_WORD = re.compile(r"[A-Za-zÀ-ÿ\u0900-\u097F']+", re.UNICODE)
_MODEL_CODE = re.compile(r"^[A-Za-z]{1,4}-?\d+[A-Za-z0-9-]*$")

# High-frequency romanized Hindi words (distinct from English/Spanish/French)
HINGLISH_WORDS = {
    "kya", "hai", "hain", "nahi", "nahin", "nhi", "kaise", "kaisa", "kaisi", "mera", "meri", "mere",
    "tera", "teri", "tum", "aap", "aapka", "aapki", "hum", "hamara", "yeh", "ye", "woh", "wo",
    "kar", "karo", "karna", "karne", "karta", "karti", "raha", "rahi", "rahe", "ho", "hoga", "hogi",
    "hua", "hui", "chahiye", "chaiye", "batao", "bataiye", "bataye", "samajh", "dikkat", "pareshan",
    "kharab", "accha", "achha", "acha", "theek", "thik", "bahut", "bohot", "bahot", "phir", "abhi",
    "jaldi", "kyu", "kyun", "kyunki", "lekin", "par", "aur", "bhi", "se", "ko", "ka", "ki", "ke",
    "mein", "mujhe", "mujhko", "kab", "kahan", "kaun", "kitna", "kitni", "wala", "wali", "wale",
    "shukriya", "dhanyavaad", "dhanyavad", "madad", "band", "chalu", "chal", "rha", "rhi",
}

# Lightweight stopword cues for offline fallback when lingua is unavailable
STOPWORDS: dict[str, set[str]] = {
    "en": {
        "the", "is", "are", "was", "were", "what", "how", "why", "when", "where", "which", "who",
        "my", "your", "this", "that", "it", "not", "does", "do", "can", "will", "with", "for",
        "and", "but", "have", "has", "help", "please", "thank", "thanks", "broken", "working",
    },
    "es": {
        "el", "la", "los", "las", "un", "una", "qué", "que", "cómo", "como", "por", "para", "con",
        "mi", "tu", "su", "es", "son", "está", "esta", "están", "no", "pero", "porque", "cuánto",
        "cuanto", "cuándo", "cuando", "dónde", "donde", "hola", "gracias", "ayuda", "funciona",
        "puedo", "tengo", "roto", "problema", "buenos", "días", "favor",
    },
    "fr": {
        "le", "la", "les", "un", "une", "des", "qu'est", "quel", "quelle", "comment", "pourquoi",
        "quand", "où", "ou", "mon", "ma", "mes", "ton", "votre", "est", "sont", "pas", "ne",
        "avec", "pour", "mais", "bonjour", "merci", "aide", "problème", "probleme", "fonctionne",
        "puis", "pouvez", "combien", "s'il", "vous", "plaît", "plait", "je", "il", "elle", "ça",
    },
}

# Words that are valid in multiple languages and should defer to conversation prior if alone
AMBIGUOUS_SHORT_WORDS = {"no", "ok", "okay", "si", "sí", "pain", "gift", "super", "merci", "hola", "hi"}


@dataclass
class LanguageSegment:
    text: str
    lang: str


@dataclass
class LanguageResult:
    primary: str                                 # en | hi | es | fr | hinglish
    confidence: float                            # 0..1
    segments: list[LanguageSegment] = field(default_factory=list)
    is_mixed: bool = False
    script: str = "latin"                        # latin | devanagari | mixed
    secondary: str | None = None
    ambiguous_short: bool = False
    source: str = "lingua"                       # lingua | heuristic | prior

    def to_dict(self) -> dict:
        return {
            "primary": self.primary,
            "confidence": round(self.confidence, 4),
            "segments": [asdict(s) for s in self.segments],
            "is_mixed": self.is_mixed,
            "script": self.script,
            "secondary": self.secondary,
            "ambiguous_short": self.ambiguous_short,
            "source": self.source,
        }


def _detect_script(text: str) -> str:
    has_dev = bool(_DEVANAGARI.search(text))
    has_lat = bool(re.search(r"[A-Za-z]", text))
    if has_dev and has_lat:
        return "mixed"
    if has_dev:
        return "devanagari"
    return "latin"


def _hinglish_score(tokens: list[str]) -> float:
    if not tokens:
        return 0.0
    hits = sum(1 for t in tokens if t in HINGLISH_WORDS)
    return hits / len(tokens)


def _heuristic_probs(tokens: list[str]) -> dict[str, float]:
    counts: dict[str, float] = {lang: 0.0 for lang in SUPPORTED}
    for tok in tokens:
        for lang, words in STOPWORDS.items():
            if tok in words:
                counts[lang] += 1.0
    # Accent/diacritic boosts for Spanish/French
    joined = " ".join(tokens)
    if any(ch in joined for ch in ("¿", "¡", "ñ", "á", "ó", "ú")):
        counts["es"] += 1.5
    if any(ch in joined for ch in ("ç", "ê", "è", "à", "ù", "œ", "î", "ô")):
        counts["fr"] += 1.5
    total = sum(counts.values())
    if total == 0:
        return {"en": 0.4, "hi": 0.1, "es": 0.25, "fr": 0.25}
    return {k: v / total for k, v in counts.items()}


class LanguageDetector:
    def __init__(self, use_lingua: bool = True):
        self.use_lingua = use_lingua
        self._detector = None
        self._failed = False
        self._lock = threading.Lock()

    def _get_lingua(self):
        if not self.use_lingua or self._failed:
            return None
        if self._detector is None:
            with self._lock:
                if self._detector is None and not self._failed:
                    try:
                        from lingua import Language, LanguageDetectorBuilder
                        self._detector = (
                            LanguageDetectorBuilder.from_languages(
                                Language.ENGLISH,
                                Language.HINDI,
                                Language.SPANISH,
                                Language.FRENCH,
                            )
                            .with_minimum_relative_distance(0.15)
                            .build()
                        )
                        logger.info("Loaded lingua language detector (EN/HI/ES/FR).")
                    except Exception as e:
                        logger.warning("lingua unavailable (%s) - using heuristic detector.", e)
                        self._failed = True
        return self._detector

    @staticmethod
    def _iso(lingua_lang) -> str:
        if lingua_lang is None:
            return "en"
        name = getattr(lingua_lang, "iso_code_639_1", None)
        if name is not None:
            return str(name.name).lower()
        return str(lingua_lang).lower()[:2]

    def _lingua_probs(self, text: str) -> dict[str, float] | None:
        det = self._get_lingua()
        if det is None:
            return None
        try:
            values = det.compute_language_confidence_values(text)
            probs = {lang: 0.0 for lang in SUPPORTED}
            for item in values:
                code = self._iso(item.language)
                if code in probs:
                    probs[code] = float(item.value)
            return probs
        except Exception as e:
            logger.warning("lingua confidence failed (%s)", e)
            return None

    def _segment_mixed_latin(self, text: str, base_lang: str) -> list[LanguageSegment]:
        """Group consecutive words into Hinglish/Hindi vs English/base segments."""
        words = text.split()
        if not words:
            return []
        segments: list[LanguageSegment] = []
        cur_lang = None
        cur_words: list[str] = []
        for w in words:
            clean = re.sub(r"[^\w'\u0900-\u097F]", "", w).lower()
            if _DEVANAGARI.search(w):
                w_lang = "hi"
            elif clean in HINGLISH_WORDS:
                w_lang = "hinglish"
            elif clean in STOPWORDS["es"] and base_lang == "es":
                w_lang = "es"
            elif clean in STOPWORDS["fr"] and base_lang == "fr":
                w_lang = "fr"
            elif clean in STOPWORDS["en"]:
                w_lang = "en"
            else:
                w_lang = cur_lang or base_lang
            if cur_lang is None:
                cur_lang = w_lang
            if w_lang == cur_lang:
                cur_words.append(w)
            else:
                segments.append(LanguageSegment(" ".join(cur_words), cur_lang))
                cur_lang = w_lang
                cur_words = [w]
        if cur_words:
            segments.append(LanguageSegment(" ".join(cur_words), cur_lang or base_lang))
        return segments

    def detect(self, text: str, prior_langs: list[str] | None = None) -> LanguageResult:
        raw = (text or "").strip()
        if not raw:
            default_lang = prior_langs[-1] if prior_langs else "en"
            return LanguageResult(primary=default_lang, confidence=1.0, segments=[], source="prior")

        script = _detect_script(raw)
        tokens = [t.lower() for t in _WORD.findall(raw)]
        short_ambiguous = (
            len(tokens) <= 2
            and (
                all(t in AMBIGUOUS_SHORT_WORDS or _MODEL_CODE.match(t) or t.isdigit() for t in tokens)
                or len(raw) <= 4
            )
        )

        # 1. Pure Devanagari -> Hindi
        if script == "devanagari":
            return LanguageResult(
                primary="hi",
                confidence=0.98,
                segments=[LanguageSegment(raw, "hi")],
                is_mixed=False,
                script="devanagari",
                source="script",
            )

        # 2. Mixed Devanagari + Latin
        if script == "mixed":
            segs = self._segment_mixed_latin(raw, "hi")
            dev_chars = len(_DEVANAGARI.findall(raw))
            lat_chars = len(re.findall(r"[A-Za-z]", raw))
            primary = "hi" if dev_chars >= lat_chars else "en"
            secondary = "en" if primary == "hi" else "hi"
            return LanguageResult(
                primary=primary,
                confidence=0.90,
                segments=segs,
                is_mixed=True,
                script="mixed",
                secondary=secondary,
                source="script",
            )

        # 3. Hinglish (romanized Hindi + English)
        hl_ratio = _hinglish_score(tokens)
        hl_hits = sum(1 for t in tokens if t in HINGLISH_WORDS)
        if hl_hits >= 2 or (hl_hits >= 1 and hl_ratio >= 0.25):
            en_hits = sum(1 for t in tokens if t in STOPWORDS["en"])
            segs = self._segment_mixed_latin(raw, "hinglish")
            is_mixed = en_hits >= 1 and hl_hits >= 1
            conf = min(0.95, 0.65 + 0.1 * hl_hits)
            return LanguageResult(
                primary="hinglish",
                confidence=conf,
                segments=segs,
                is_mixed=is_mixed,
                script="latin",
                secondary="en" if is_mixed else None,
                source="heuristic",
            )

        # 4. Lingua or heuristic probabilities + conversation prior
        probs = self._lingua_probs(raw)
        source = "lingua"
        if probs is None:
            probs = _heuristic_probs(tokens)
            source = "heuristic"

        # Check lingua multi-language segments if available and text is long enough
        det = self._get_lingua()
        lingua_segs: list[LanguageSegment] = []
        is_mixed = False
        secondary = None
        if det is not None and len(tokens) >= 6:
            try:
                detected_segs = det.detect_multiple_languages_of(raw)
                if len(detected_segs) >= 2:
                    lang_tok_counts: Counter[str] = Counter()
                    for seg in detected_segs:
                        code = self._iso(seg.language)
                        part = raw[seg.start_index:seg.end_index].strip()
                        if part:
                            lingua_segs.append(LanguageSegment(part, code))
                            lang_tok_counts[code] += len(part.split())
                    total_seg_toks = sum(lang_tok_counts.values()) or 1
                    significant = [
                        (lang, cnt / total_seg_toks)
                        for lang, cnt in lang_tok_counts.most_common()
                        if cnt / total_seg_toks >= 0.20
                    ]
                    if len(significant) >= 2:
                        is_mixed = True
                        secondary = significant[1][0]
            except Exception:
                pass

        # Apply conversation prior for short/ambiguous inputs
        if prior_langs:
            prior_counts = Counter(prior_langs[-3:])
            total_prior = sum(prior_counts.values())
            prior_weight = 0.65 if short_ambiguous else 0.15
            weighted = {}
            for lang in SUPPORTED:
                p_prior = (prior_counts.get(lang, 0) / total_prior) if total_prior else 0.25
                # If prior was hinglish, treat it as boosting en/hi equally unless overridden
                if prior_counts.get("hinglish", 0) and lang == "en":
                    p_prior += 0.2
                weighted[lang] = (1 - prior_weight) * probs.get(lang, 0.0) + prior_weight * p_prior
            probs = weighted
            if short_ambiguous:
                source = "prior"

        primary = max(probs, key=probs.get)
        conf = float(probs[primary])

        # If still low confidence and we have a prior, lean on last conversation language
        if short_ambiguous and prior_langs and conf < 0.55:
            primary = prior_langs[-1]
            conf = 0.70
            source = "prior"

        if not lingua_segs:
            lingua_segs = [LanguageSegment(raw, primary)]

        return LanguageResult(
            primary=primary,
            confidence=conf,
            segments=lingua_segs,
            is_mixed=is_mixed,
            script=script,
            secondary=secondary,
            ambiguous_short=short_ambiguous,
            source=source,
        )


language_detector = LanguageDetector()
