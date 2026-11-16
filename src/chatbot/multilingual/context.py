"""Task 6 - Cross-lingual conversation state, preference commands, and follow-up rewriting."""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field

LANGUAGE_NAMES = {
    "en": "English",
    "hi": "Hindi",
    "es": "Spanish",
    "fr": "French",
    "hinglish": "Hinglish (romanized Hindi + English)",
}

PREFERENCE_PATTERNS: dict[str, list[str]] = {
    "en": [
        r"\b(reply|answer|speak|respond|talk|write) in english\b",
        r"\benglish please\b",
        r"\bswitch to english\b",
    ],
    "hi": [
        r"\b(reply|answer|speak|respond|talk) in hindi\b",
        r"\bhindi mein (batao|bataye|bataiye|likho)\b",
        r"हिंदी में (बताओ|बताइए|लिखो|जवाब)",
        r"\bhindi please\b",
    ],
    "es": [
        r"\b(reply|answer|speak|respond|talk) in spanish\b",
        r"\ben espa[ñn]ol\b",
        r"\bresponde en espa[ñn]ol\b",
        r"\bspanish please\b",
    ],
    "fr": [
        r"\b(reply|answer|speak|respond|talk) in french\b",
        r"\ben fran[çc]ais\b",
        r"\br[ée]ponds? en fran[çc]ais\b",
        r"\bfrench please\b",
    ],
    "hinglish": [
        r"\bhinglish mein\b",
        r"\b(reply|answer|speak) in hinglish\b",
    ],
}

_COMPILED_PREFS = {lang: [re.compile(p, re.I) for p in pats] for lang, pats in PREFERENCE_PATTERNS.items()}

# Pronouns / elliptical follow-up markers in English pivot text
_FOLLOWUP_RE = re.compile(
    r"\b(it|its|it's|this|that|they|them|their|the device|the product|same one|warranty|price|cost|return)\b",
    re.I,
)
_PRONOUN_RE = re.compile(r"\b(it|its|this|that|they|them)\b", re.I)

# Known domain entities + model codes to track across language switches
_ENTITY_PATTERNS = [
    re.compile(r"\bSmartWidget\s+Pro\b", re.I),
    re.compile(r"\bSmartWidget\b", re.I),
    re.compile(r"\b[A-Z]{1,4}-\d{2,}[A-Za-z0-9-]*\b"),
]

LOCALIZED_CLARIFICATIONS = {
    "missing_image": {
        "en": "Please upload an image so I can identify or inspect it.",
        "hi": "कृपया एक तस्वीर अपलोड करें ताकि मैं इसे देख और पहचान सकूँ।",
        "es": "Por favor, sube una imagen para que pueda identificarla o revisarla.",
        "fr": "Veuillez télécharger une image afin que je puisse l'identifier ou l'examiner.",
        "hinglish": "Please ek image upload karein taaki main use dekh kar pehchan sakoon.",
    },
    "unclear_image": {
        "en": "The image is unclear. Please upload a sharper, better-lit image.",
        "hi": "तस्वीर साफ नहीं है। कृपया बेहतर रोशनी में एक स्पष्ट तस्वीर अपलोड करें।",
        "es": "La imagen no está clara. Por favor, sube una foto más nítida y mejor iluminada.",
        "fr": "L'image n'est pas claire. Veuillez télécharger une photo plus nette et mieux éclairée.",
        "hinglish": "Image clear nahi hai. Please ek sharper aur better-lit photo upload karein.",
    },
    "ambiguous_query": {
        "en": "Could you clarify which product or topic you mean?",
        "hi": "क्या आप स्पष्ट कर सकते हैं कि आप किस उत्पाद या विषय के बारे में पूछ रहे हैं?",
        "es": "¿Podrías aclarar a qué producto o tema te refieres?",
        "fr": "Pourriez-vous préciser de quel produit ou sujet vous parlez ?",
        "hinglish": "Kya aap clarify kar sakte hain ki aap kis product ya topic ke baare mein pooch rahe hain?",
    },
}


@dataclass
class MultilingualState:
    preferred_lang: str | None = None
    lang_history: list[str] = field(default_factory=list)
    active_entities: list[str] = field(default_factory=list)
    active_topic: str | None = None
    last_intent: str | None = None

    @classmethod
    def from_metadata(cls, meta: dict | None) -> "MultilingualState":
        raw = (meta or {}).get("ml_state") or {}
        return cls(
            preferred_lang=raw.get("preferred_lang"),
            lang_history=list(raw.get("lang_history") or []),
            active_entities=list(raw.get("active_entities") or []),
            active_topic=raw.get("active_topic"),
            last_intent=raw.get("last_intent"),
        )

    def to_dict(self) -> dict:
        return asdict(self)


def detect_language_preference(text: str) -> str | None:
    if not text:
        return None
    for lang, patterns in _COMPILED_PREFS.items():
        if any(p.search(text) for p in patterns):
            return lang
    return None


def resolve_response_language(
    detected_lang: str,
    state: MultilingualState,
    explicit_override: str | None = None,
    pref_cmd: str | None = None,
) -> str:
    if explicit_override and explicit_override != "auto":
        return explicit_override
    if pref_cmd:
        return pref_cmd
    if state.preferred_lang:
        return state.preferred_lang
    return detected_lang or "en"


def extract_entities(text: str) -> list[str]:
    if not text:
        return []
    found: list[str] = []
    for pat in _ENTITY_PATTERNS:
        for m in pat.finditer(text):
            val = m.group(0).strip()
            if not any(val.lower() in existing.lower() for existing in found):
                found.append(val)
    return found


def rewrite_cross_lingual_query(
    pivot_query: str,
    history_pivots: list[str],
    active_entities: list[str],
) -> tuple[str, bool]:
    """Resolve pronouns / elliptical follow-ups in English pivot text.

    Returns (rewritten_query, was_rewritten).
    """
    q = (pivot_query or "").strip()
    if not q:
        return q, False

    has_entities_in_q = bool(extract_entities(q))
    if has_entities_in_q:
        return q, False

    if not active_entities and history_pivots:
        for prev in reversed(history_pivots):
            ents = extract_entities(prev)
            if ents:
                active_entities = ents
                break

    if not active_entities:
        return q, False

    primary_entity = active_entities[-1]
    if _PRONOUN_RE.search(q):
        rewritten = _PRONOUN_RE.sub(primary_entity, q, count=1)
        return rewritten, True

    # Short elliptical follow-ups like "What about warranty?" or "How much?"
    if len(q.split()) <= 6 and _FOLLOWUP_RE.search(q):
        return f"{primary_entity} {q}", True

    return q, False


def localized_clarification(kind: str, lang: str) -> str:
    table = LOCALIZED_CLARIFICATIONS.get(kind, LOCALIZED_CLARIFICATIONS["ambiguous_query"])
    return table.get(lang, table["en"])
