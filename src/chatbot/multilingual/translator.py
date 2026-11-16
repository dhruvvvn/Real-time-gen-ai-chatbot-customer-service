"""Task 6 - Open-source translation layer with protected spans & LRU caching.

Supports:
- NLLB-200 (`facebook/nllb-200-distilled-600M`) - single model for EN/HI/ES/FR.
- Helsinki-NLP `opus-mt-{src}-{tgt}` - lighter per-pair alternative.
- Hinglish (romanized Hindi) rule-assisted glossing so mixed Hindi-English queries
  pivot cleanly to English even without a dedicated Hinglish NMT model.
- Protected-span masking so product names ("SmartWidget Pro"), model codes
  ("SW-200"), URLs, and numbers are never mangled by translation.
"""
from __future__ import annotations

import logging
import re
import threading
from functools import lru_cache
from typing import Iterable

from chatbot.config import settings
from chatbot.multilingual.detector import LanguageSegment

logger = logging.getLogger(__name__)

NLLB_LANG_CODES = {
    "en": "eng_Latn",
    "hi": "hin_Deva",
    "es": "spa_Latn",
    "fr": "fra_Latn",
    "de": "deu_Latn",
}

_URL_RE = re.compile(r"https?://\S+|www\.\S+")
_MODEL_CODE_RE = re.compile(r"\b[A-Z]{1,4}-\d{2,}[A-Za-z0-9-]*\b")

# Common Hinglish -> English glosses for romanized Hindi customer-service queries
HINGLISH_GLOSS = {
    "mera": "my", "meri": "my", "mere": "my",
    "yeh": "this", "ye": "this", "woh": "that", "wo": "that",
    "kya": "what", "kaise": "how", "kaisa": "how", "kaisi": "how",
    "kyu": "why", "kyun": "why", "kab": "when", "kahan": "where", "kitna": "how much", "kitni": "how much",
    "hai": "is", "hain": "are", "tha": "was", "thi": "was", "hoga": "will be",
    "nahi": "not", "nahin": "not", "nhi": "not",
    "kaam": "work", "kar": "do", "karo": "do", "karna": "to do", "karta": "does", "karti": "does",
    "raha": "ing", "rahi": "ing", "rahe": "ing", "rha": "ing", "rhi": "ing",
    "chalu": "start", "band": "off", "kharab": "broken", "tuta": "broken", "toota": "broken",
    "dikkat": "problem", "pareshan": "frustrated", "gussa": "angry", "bakwas": "terrible",
    "accha": "good", "achha": "good", "acha": "good", "badhiya": "great", "theek": "okay", "thik": "okay",
    "shukriya": "thank you", "dhanyavaad": "thank you", "dhanyavad": "thank you",
    "madad": "help", "chahiye": "need", "chaiye": "need",
    "batao": "tell me", "bataiye": "please tell me", "samajh": "understand",
    "jaldi": "quickly", "abhi": "right now", "phir": "again", "se": "from",
    "aur": "and", "lekin": "but", "par": "but", "bhi": "also", "mein": "in", "ko": "to",
    "ka": "of", "ki": "of", "ke": "of", "mujhe": "to me", "aap": "you",
}


def mask_protected_spans(text: str, extra_terms: Iterable[str] | None = None) -> tuple[str, dict[str, str]]:
    """Replace URLs, model codes, and configured product terms with placeholders."""
    mapping: dict[str, str] = {}
    masked = text

    def _sub(pattern: re.Pattern[str], src: str) -> str:
        def _repl(match: re.Match[str]) -> str:
            token = f"__SPAN_{len(mapping)}__"
            mapping[token] = match.group(0)
            return token
        return pattern.sub(_repl, src)

    terms = list(settings.multilingual.protected_terms or [])
    if extra_terms:
        terms.extend(extra_terms)
    # Longest terms first so "SmartWidget Pro" is masked before "SmartWidget"
    for term in sorted({t for t in terms if t}, key=len, reverse=True):
        masked = _sub(re.compile(re.escape(term)), masked)

    masked = _sub(_URL_RE, masked)
    masked = _sub(_MODEL_CODE_RE, masked)
    return masked, mapping


def restore_protected_spans(text: str, mapping: dict[str, str]) -> str:
    restored = text
    for token, original in mapping.items():
        restored = restored.replace(token, original)
    return restored


def _hinglish_to_english(text: str) -> str:
    """Lightweight word/phrase gloss for romanized Hindi -> English pivot."""
    # Common multi-word phrases first
    phrase_map = [
        (r"\bkaam nahi kar raha\b", "is not working"),
        (r"\bkaam nahi kar rahi\b", "is not working"),
        (r"\bchal nahi raha\b", "is not working"),
        (r"\bchalu nahi ho raha\b", "is not turning on"),
        (r"\brestart nahi ho raha\b", "is not restarting"),
        (r"\bon nahi ho raha\b", "is not turning on"),
        (r"\bsamajh nahi aa raha\b", "do not understand"),
        (r"\bkitni der\b", "how long"),
        (r"\bkitna time\b", "how much time"),
        (r"\bphir se\b", "again"),
        (r"\babhi bhi\b", "still"),
    ]
    out = text
    for pat, repl in phrase_map:
        out = re.sub(pat, repl, out, flags=re.I)

    words = out.split()
    mapped = []
    for w in words:
        m = re.match(r"^([^\w]*)(.*?)([^\w]*)$", w)
        if not m:
            mapped.append(w)
            continue
        pre, core, post = m.groups()
        gloss = HINGLISH_GLOSS.get(core.lower())
        mapped.append(f"{pre}{gloss}{post}" if gloss else w)
    return " ".join(mapped)


class Translator:
    def __init__(self, backend: str | None = None):
        self.backend = (backend or settings.multilingual.translator_backend or "nllb").lower()
        self._nllb_model = None
        self._nllb_tokenizer = None
        self._nllb_failed = False
        self._opus_pipes: dict[tuple[str, str], object] = {}
        self._opus_failed: set[tuple[str, str]] = set()
        self._lock = threading.Lock()

    @property
    def available(self) -> bool:
        if self.backend == "none":
            return False
        if self.backend == "nllb":
            return self._load_nllb()[0] is not None
        return True

    def _load_nllb(self):
        if self._nllb_failed:
            return None, None
        if self._nllb_model is None:
            with self._lock:
                if self._nllb_model is None and not self._nllb_failed:
                    try:
                        from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
                        model_id = settings.multilingual.nllb_model
                        self._nllb_tokenizer = AutoTokenizer.from_pretrained(model_id)
                        self._nllb_model = AutoModelForSeq2SeqLM.from_pretrained(model_id)
                        logger.info("Loaded NLLB translator %s", model_id)
                    except Exception as e:
                        logger.warning("NLLB translator unavailable (%s) - will degrade gracefully.", e)
                        self._nllb_failed = True
        return self._nllb_model, self._nllb_tokenizer

    def _load_opus(self, src: str, tgt: str):
        pair = (src, tgt)
        if pair in self._opus_failed:
            return None
        if pair not in self._opus_pipes:
            with self._lock:
                if pair not in self._opus_pipes and pair not in self._opus_failed:
                    try:
                        from transformers import pipeline
                        model_id = settings.multilingual.opus_model_pattern.format(src=src, tgt=tgt)
                        self._opus_pipes[pair] = pipeline("translation", model=model_id, device=-1)
                        logger.info("Loaded OPUS-MT translator %s", model_id)
                    except Exception as e:
                        logger.warning("OPUS-MT (%s->%s) unavailable (%s)", src, tgt, e)
                        self._opus_failed.add(pair)
        return self._opus_pipes.get(pair)

    def _translate_raw(self, text: str, src_lang: str, tgt_lang: str) -> tuple[str, bool]:
        """Returns (translated_text, used_model)."""
        if not text.strip() or src_lang == tgt_lang:
            return text, False
        if self.backend == "none":
            return text, False

        if self.backend == "nllb":
            model, tok = self._load_nllb()
            if model is not None and tok is not None:
                src_code = NLLB_LANG_CODES.get(src_lang)
                tgt_code = NLLB_LANG_CODES.get(tgt_lang)
                if src_code and tgt_code:
                    try:
                        tok.src_lang = src_code
                        inputs = tok(text, return_tensors="pt", truncation=True, max_length=512)
                        tgt_id = tok.convert_tokens_to_ids(tgt_code)
                        outputs = model.generate(**inputs, forced_bos_token_id=tgt_id, max_new_tokens=300)
                        return tok.batch_decode(outputs, skip_special_tokens=True)[0], True
                    except Exception as e:
                        logger.warning("NLLB translation failed (%s->%s): %s", src_lang, tgt_lang, e)

        if self.backend in ("opus", "nllb"):
            pipe = self._load_opus(src_lang, tgt_lang)
            if pipe is not None:
                try:
                    res = pipe(text, max_length=512)
                    if res and isinstance(res, list):
                        return res[0].get("translation_text", text), True
                except Exception as e:
                    logger.warning("OPUS-MT translation failed (%s->%s): %s", src_lang, tgt_lang, e)

        return text, False

    @lru_cache(maxsize=512)
    def _cached_translate(self, text: str, src_lang: str, tgt_lang: str) -> tuple[str, bool]:
        return self._translate_raw(text, src_lang, tgt_lang)

    def translate(
        self,
        text: str,
        src_lang: str,
        tgt_lang: str,
        extra_protected: Iterable[str] | None = None,
    ) -> tuple[str, bool]:
        """Translate `text` from `src_lang` to `tgt_lang`, preserving protected spans."""
        if not text or not text.strip() or src_lang == tgt_lang:
            return text, False

        masked, span_map = mask_protected_spans(text, extra_terms=extra_protected)
        if src_lang == "hinglish" and tgt_lang == "en":
            translated = _hinglish_to_english(masked)
            return restore_protected_spans(translated, span_map), True

        # If target is hinglish, translate to Hindi or keep English?
        # For NMT models without Hinglish support, translate to Hindi (`hi`) if NMT is available.
        effective_tgt = "hi" if tgt_lang == "hinglish" else tgt_lang
        effective_src = "hi" if src_lang == "hinglish" else src_lang
        translated, used_model = self._cached_translate(masked, effective_src, effective_tgt)
        return restore_protected_spans(translated, span_map), used_model

    def to_pivot(
        self,
        text: str,
        src_lang: str,
        segments: list[LanguageSegment] | None = None,
        extra_protected: Iterable[str] | None = None,
    ) -> tuple[str, bool]:
        """Translate user input (including mixed-language segments) into English pivot."""
        pivot = settings.multilingual.pivot_language
        if not text or not text.strip() or src_lang == pivot:
            return text, False

        if segments and len(segments) > 1:
            parts: list[str] = []
            any_model = False
            for seg in segments:
                if seg.lang == pivot:
                    parts.append(seg.text)
                else:
                    tr, ok = self.translate(seg.text, seg.lang, pivot, extra_protected=extra_protected)
                    parts.append(tr)
                    any_model = any_model or ok
            return " ".join(p for p in parts if p).strip(), any_model

        return self.translate(text, src_lang, pivot, extra_protected=extra_protected)

    def from_pivot(
        self,
        text: str,
        tgt_lang: str,
        extra_protected: Iterable[str] | None = None,
    ) -> tuple[str, bool]:
        """Translate English pivot response into `tgt_lang`."""
        pivot = settings.multilingual.pivot_language
        if not text or not text.strip() or tgt_lang == pivot:
            return text, False
        if tgt_lang == "hinglish":
            # Keep English or translate to Hindi? For Hinglish users, clear English or Hindi works;
            # if NMT is available and user prefers Hindi, translate to `hi`, else keep clean English.
            return text, False
        return self.translate(text, pivot, tgt_lang, extra_protected=extra_protected)


translator = Translator()
