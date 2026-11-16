"""Task 5 Evaluation: Accuracy, Macro-F1, Confusion Matrix (Model vs Lexicon ablation)."""
import json
import sys
from pathlib import Path
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from chatbot.sentiment.analyzer import LABELS, SentimentAnalyzer

DATA_PATH = ROOT / "data" / "eval" / "sentiment_cs.jsonl"


def evaluate(analyzer: SentimentAnalyzer, rows: list[dict], name: str) -> None:
    y_true = [r["label"] for r in rows]
    y_pred = [analyzer.analyze(r["text"]).label for r in rows]
    acc = accuracy_score(y_true, y_pred)
    macro_f1 = f1_score(y_true, y_pred, labels=list(LABELS), average="macro", zero_division=0)
    cm = confusion_matrix(y_true, y_pred, labels=list(LABELS))

    print(f"\n=== {name} (n={len(rows)}) ===")
    print(f"Accuracy : {acc:.4f}")
    print(f"Macro-F1 : {macro_f1:.4f}")
    print("Confusion Matrix (rows=true, cols=pred; order=negative, neutral, positive):")
    print(cm)
    print(classification_report(y_true, y_pred, labels=list(LABELS), zero_division=0))


def main() -> None:
    rows = [json.loads(line) for line in DATA_PATH.read_text(encoding="utf-8").splitlines() if line.strip()]
    lex_analyzer = SentimentAnalyzer(use_model=False)
    evaluate(lex_analyzer, rows, "Lexicon + Rules (Offline Fallback)")

    model_analyzer = SentimentAnalyzer(use_model=True)
    if model_analyzer.model_available:
        evaluate(model_analyzer, rows, f"Transformer ({model_analyzer.model_name}) + Rules")
    else:
        print("\n[INFO] Transformer sentiment model not downloaded yet; run scripts/download_models.py to evaluate it.")


if __name__ == "__main__":
    main()
