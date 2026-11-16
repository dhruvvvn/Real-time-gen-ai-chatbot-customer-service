"""Task 6 Evaluation: Language ID, Mixed-language, Prior Ambiguity, and Cross-Lingual Rewrite."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from chatbot.multilingual.context import rewrite_cross_lingual_query
from chatbot.multilingual.detector import LanguageDetector

DATA_PATH = ROOT / "data" / "eval" / "multilingual_eval.jsonl"


def main() -> None:
    rows = [json.loads(line) for line in DATA_PATH.read_text(encoding="utf-8").splitlines() if line.strip()]
    det = LanguageDetector(use_lingua=True)

    correct = 0
    mixed_total = 0
    mixed_correct = 0
    latencies = []

    for r in rows:
        t0 = time.perf_counter()
        res = det.detect(r["text"], prior_langs=r.get("prior"))
        latencies.append((time.perf_counter() - t0) * 1000)

        ok = res.primary == r["lang"]
        correct += int(ok)
        if r.get("is_mixed"):
            mixed_total += 1
            if res.is_mixed:
                mixed_correct += 1
        if not ok:
            print(f"[MISS] expected={r['lang']} got={res.primary} text={r['text']!r}")

    print(f"\n=== Task 6 Language ID Evaluation (n={len(rows)}) ===")
    print(f"Accuracy          : {correct / len(rows):.4f} ({correct}/{len(rows)})")
    if mixed_total:
        print(f"Mixed-lang detect : {mixed_correct / mixed_total:.4f} ({mixed_correct}/{mixed_total})")
    print(f"Mean latency      : {sum(latencies) / len(latencies):.2f} ms")

    # Cross-lingual follow-up rewrite check
    rewritten, changed = rewrite_cross_lingual_query(
        "How much does it cost?", ["What is the warranty for SmartWidget Pro?"], ["SmartWidget Pro"]
    )
    print(f"Follow-up rewrite : changed={changed}, query={rewritten!r}")


if __name__ == "__main__":
    main()
