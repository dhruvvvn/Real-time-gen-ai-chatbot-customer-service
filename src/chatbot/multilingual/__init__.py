"""Task 6 - Multilingual language detection, translation, and cross-lingual context."""
from chatbot.multilingual.detector import LanguageDetector, LanguageResult, language_detector
from chatbot.multilingual.translator import Translator, translator
from chatbot.multilingual.context import (
    MultilingualState,
    detect_language_preference,
    resolve_response_language,
    rewrite_cross_lingual_query,
)

__all__ = [
    "LanguageDetector",
    "LanguageResult",
    "language_detector",
    "Translator",
    "translator",
    "MultilingualState",
    "detect_language_preference",
    "resolve_response_language",
    "rewrite_cross_lingual_query",
]
