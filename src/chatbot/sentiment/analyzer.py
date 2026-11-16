"""Task 5 - Sentiment analyzer (positive / neutral / negative + intensity + emotions).

Pipeline per message:
    1. Pre-process (strip URLs, squeeze repeated letters "sooo" -> "soo", keep emojis).
    2. Transformer classifier `cardiffnlp/twitter-xlm-roberta-base-sentiment`
       (multilingual XLM-R fine-tuned on tweets in 8 languages -> also covers Task 6).
       Falls back to a multilingual lexicon scorer with negation handling when offline.
    3. Rule layer: customer-service emotion cues (frustration, anger, confusion,
       urgency, gratitude, hand-off request) + sarcasm guard that can override the model.
    4. Intensity = label confidence boosted by ALL-CAPS, "!!!", anger cues.
"""
from __future__ import annotations

import logging
import re
import threading
from dataclasses import asdict, dataclass, field

from chatbot.config import settings
from chatbot.sentiment.lexicon import (
    COMPILED_EMOTIONS, COMPILED_SARCASM, INTENSIFIERS, NEGATIVE_WORDS, NEGATORS, POSITIVE_WORDS,
)

logger = logging.getLogger(__name__)

LABELS = ("negative", "neutral", "positive")
_URL = re.compile(r"https?://\S+|www\.\S+")
_REPEAT = re.compile(r"(\w)\1{2,}")
_TOKEN = re.compile(r"[\w'\u0900-\u097F]+", re.UNICODE)
NEGATIVE_EMOTIONS = {"frustration", "anger"}


@dataclass
class SentimentResult:
    label: str                                   # positive | neutral | negative
    score: float                                 # confidence of `label` (0..1)
    polarity: float                              # P(pos) - P(neg)  in [-1, 1]
    intensity: float                             # 0..1, how strongly the emotion is expressed
    emotions: list[str] = field(default_factory=list)
    scores: dict[str, float] = field(default_factory=dict)
    source: str = "model"                        # model | lexicon
    overridden: str | None = None                # reason if rules changed the model label

    def to_dict(self) -> dict:
        d = asdict(self)
        d["score"] = round(self.score, 4)
        d["polarity"] = round(self.polarity, 4)
        d["intensity"] = round(self.intensity, 4)
        d["scores"] = {k: round(v, 4) for k, v in self.scores.items()}
        return d


def preprocess(text: str) -> str:
    text = _URL.sub("http", text or "")
    text = _REPEAT.sub(r"\1\1", text)
    return " ".join(text.split())


def detect_emotions(text: str) -> list[str]:
    return [name for name, patterns in COMPILED_EMOTIONS.items() if any(p.search(text) for p in patterns)]


def is_sarcastic(text: str) -> bool:
    return any(p.search(text) for p in COMPILED_SARCASM)


def lexicon_scores(text: str) -> dict[str, float]:
    """Negation-aware lexicon scorer -> pseudo-probabilities over the 3 labels."""
    tokens = [t.lower() for t in _TOKEN.findall(text)]
    pos = neg = 0.0
    for i, tok in enumerate(tokens):
        window = tokens[max(0, i - 3):i]
        negated = any(w in NEGATORS for w in window)
        boost = 1.5 if any(w in INTENSIFIERS for w in window) else 1.0
        if tok in POSITIVE_WORDS:
            if negated:
                neg += 1.0 * boost
            else:
                pos += 1.0 * boost
        elif tok in NEGATIVE_WORDS:
            if negated:
                pos += 0.5 * boost       # "not bad" is weakly positive
            else:
                neg += 1.0 * boost
    # Post-positive Hindi/Hinglish negation: "kaam nahi kar raha" -> verb then 'nahi'
    if any(t in ("nahi", "nahin", "नहीं") for t in tokens) and pos == 0:
        neg += 0.75
    total = pos + neg
    if total == 0:
        return {"negative": 0.1, "neutral": 0.8, "positive": 0.1}
    polarity = (pos - neg) / total
    strength = min(1.0, total / 3.0)             # more cue words -> less neutral
    neutral = max(0.05, 1.0 - strength)
    rest = 1.0 - neutral
    p_pos = rest * (1 + polarity) / 2
    p_neg = rest * (1 - polarity) / 2
    return {"negative": p_neg, "neutral": neutral, "positive": p_pos}


class SentimentAnalyzer:
    def __init__(self, model_name: str | None = None, use_model: bool | None = None):
        self.model_name = model_name or settings.sentiment.model_name
        self.use_model = settings.sentiment.use_model if use_model is None else use_model
        self._pipe = None
        self._failed = False
        self._lock = threading.Lock()

    # ------------------------------------------------------------------ model loading
    @property
    def model_available(self) -> bool:
        return self._load() is not None

    def _load(self):
        if not self.use_model or self._failed:
            return None
        if self._pipe is None:
            with self._lock:
                if self._pipe is None and not self._failed:
                    try:
                        from transformers import pipeline
                        self._pipe = pipeline(
                            "text-classification", model=self.model_name, tokenizer=self.model_name,
                            top_k=None, truncation=True, max_length=256, device=-1,
                        )
                        logger.info("Loaded sentiment model %s", self.model_name)
                    except Exception as e:  # offline / not downloaded / missing sentencepiece
                        logger.warning("Sentiment model unavailable (%s) - using lexicon fallback.", e)
                        self._failed = True
        return self._pipe

    def _model_scores(self, text: str) -> dict[str, float] | None:
        pipe = self._load()
        if pipe is None:
            return None
        try:
            out = pipe(text)
            rows = out[0] if out and isinstance(out[0], list) else out
            scores = {}
            for row in rows:
                label = str(row["label"]).lower()
                label = {"label_0": "negative", "label_1": "neutral", "label_2": "positive"}.get(label, label)
                scores[label] = float(row["score"])
            return {k: scores.get(k, 0.0) for k in LABELS}
        except Exception as e:
            logger.warning("Sentiment inference failed (%s) - lexicon fallback.", e)
            return None

    # ------------------------------------------------------------------ public API
    def analyze(self, text: str) -> SentimentResult:
        clean = preprocess(text)
        if not clean:
            return SentimentResult("neutral", 1.0, 0.0, 0.0, [], {"negative": 0.0, "neutral": 1.0, "positive": 0.0}, "lexicon")

        scores = self._model_scores(clean)
        source = "model"
        if scores is None:
            scores = lexicon_scores(clean)
            source = "lexicon"

        emotions = detect_emotions(clean)
        label = max(scores, key=scores.get)
        overridden = None

        # --- rule layer -------------------------------------------------------------
        if is_sarcastic(clean):
            if label != "negative":
                overridden = "sarcasm"
            label = "negative"
            if "frustration" not in emotions:
                emotions.append("frustration")
        elif label == "positive" and NEGATIVE_EMOTIONS & set(emotions):
            margin = scores["positive"] - scores["negative"]
            if margin < 0.5:
                label, overridden = "negative", "negative_cue_over_weak_positive"
        elif label == "neutral" and NEGATIVE_EMOTIONS & set(emotions):
            label, overridden = "negative", "negative_cue_over_neutral"
        elif label == "neutral" and "gratitude" in emotions and not NEGATIVE_EMOTIONS & set(emotions) \
                and scores["negative"] < 0.3:
            label, overridden = "positive", "gratitude_cue"

        polarity = scores["positive"] - scores["negative"]
        if overridden and label == "negative":
            polarity = min(polarity, -0.35)
        elif overridden and label == "positive":
            polarity = max(polarity, 0.35)
        confidence = scores[label] if not overridden else max(scores[label], 0.6)

        return SentimentResult(
            label=label, score=confidence, polarity=polarity,
            intensity=self._intensity(text, label, confidence, emotions),
            emotions=emotions, scores=scores, source=source, overridden=overridden,
        )

    @staticmethod
    def _intensity(raw: str, label: str, confidence: float, emotions: list[str]) -> float:
        if label == "neutral":
            base = 0.15 if not emotions else 0.3
        else:
            base = confidence * 0.7
        words = re.findall(r"[A-Za-z]{3,}", raw or "")
        if words and sum(w.isupper() for w in words) / len(words) >= 0.5:
            base += 0.15
        if "!!" in (raw or "") or "??" in (raw or ""):
            base += 0.1
        if "anger" in emotions:
            base += 0.2
        if "frustration" in emotions:
            base += 0.1
        if "urgency" in emotions:
            base += 0.05
        return round(min(1.0, base), 4)


sentiment_analyzer = SentimentAnalyzer()
