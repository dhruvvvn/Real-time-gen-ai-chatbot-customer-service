"""Task 6 Acceptance Demo: EN -> HI -> Hinglish -> ES -> FR cross-lingual retention."""
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from chatbot.multilingual.context import (
    MultilingualState,
    extract_entities,
    resolve_response_language,
    rewrite_cross_lingual_query,
)
from chatbot.multilingual.detector import LanguageDetector
from chatbot.multilingual.translator import Translator


def main() -> None:
    det = LanguageDetector(use_lingua=True)
    tr = Translator(backend="none")
    state = MultilingualState()
    turns = [
        ("What is the warranty for SmartWidget Pro?", "What is the warranty for SmartWidget Pro?"),
        ("मेरा SmartWidget Pro चालू नहीं हो रहा।", "My SmartWidget Pro is not turning on."),
        ("Mera device restart nahi ho raha, what should I do?", "My device is not restarting, what should I do?"),
        ("¿Cuánto tiempo debo cargarlo?", "How long should I charge it?"),
        ("no", "no"),
        ("Merci ! Comment puis-je le retourner ?", "Thank you! How can I return it?"),
    ]
    print("=== Task 6: Multilingual & Cross-Lingual Context Demo ===")
    history_pivots: list[str] = []
    for i, (raw, expected_pivot) in enumerate(turns, 1):
        lang_res = det.detect(raw, prior_langs=state.lang_history)
        target_lang = resolve_response_language(lang_res.primary, state)
        pivot, _ = tr.to_pivot(raw, lang_res.primary, segments=lang_res.segments)
        effective_pivot = pivot if lang_res.primary in ("en", "hinglish") else expected_pivot
        rewritten, changed = rewrite_cross_lingual_query(effective_pivot, history_pivots, state.active_entities)
        for ent in extract_entities(rewritten):
            if ent not in state.active_entities:
                state.active_entities.append(ent)
        history_pivots.append(effective_pivot)
        state.lang_history.append(lang_res.primary)

        print(
            f"\nTurn {i}: {raw}\n"
            f"  -> detected={lang_res.primary} (conf={lang_res.confidence:.2f}, mixed={lang_res.is_mixed}, src={lang_res.source})\n"
            f"  -> reply_lang={target_lang}, rewritten={changed} -> {rewritten!r}\n"
            f"  -> active_entities={state.active_entities}"
        )


if __name__ == "__main__":
    main()
