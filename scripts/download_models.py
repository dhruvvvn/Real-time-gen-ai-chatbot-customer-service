"""Pre-download open-source HuggingFace models for Tasks 5 & 6 (run once when online)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from chatbot.config import settings


def main() -> None:
    from transformers import AutoModelForSeq2SeqLM, AutoModelForSequenceClassification, AutoTokenizer

    print(f"[1/2] Downloading sentiment model: {settings.sentiment.model_name}")
    AutoTokenizer.from_pretrained(settings.sentiment.model_name)
    AutoModelForSequenceClassification.from_pretrained(settings.sentiment.model_name)

    if settings.multilingual.translator_backend == "nllb":
        print(f"[2/2] Downloading NLLB translator: {settings.multilingual.nllb_model}")
        AutoTokenizer.from_pretrained(settings.multilingual.nllb_model)
        AutoModelForSeq2SeqLM.from_pretrained(settings.multilingual.nllb_model)
    else:
        print(f"[2/2] Translator backend is {settings.multilingual.translator_backend}; skipping NLLB.")

    print("All models cached locally.")


if __name__ == "__main__":
    main()
