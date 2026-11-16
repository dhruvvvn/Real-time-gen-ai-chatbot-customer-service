"""Task 5 Acceptance Demo: Sentiment detection, trend tracking & escalation."""
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from chatbot.sentiment.analyzer import SentimentAnalyzer
from chatbot.sentiment.policy import decide_tone
from chatbot.sentiment.tracker import compute_trend


def main() -> None:
    analyzer = SentimentAnalyzer(use_model=False)
    turns = [
        "Hi, what is the warranty for SmartWidget Pro?",
        "I tried holding the power button but it is still not working, very frustrating.",
        "This is the 3rd time it failed today! Terrible product!",
        "Okay, charging it for 30 minutes fixed it. Thank you!",
    ]
    pols, labels = [], []
    print("=== Task 5: Sentiment-Aware Dialogue Demo ===")
    for i, text in enumerate(turns, 1):
        res = analyzer.analyze(text)
        pols.append(res.polarity)
        labels.append(res.label)
        trend = compute_trend(pols, labels)
        tone = decide_tone(res, trend, conversation_id="demo-task5")
        print(
            f"\nTurn {i}: {text}\n"
            f"  -> sentiment={res.label} (score={res.score:.2f}, intensity={res.intensity:.2f}, emotions={res.emotions})\n"
            f"  -> trend={trend.trend}, neg_streak={trend.negative_streak}, rolling={trend.rolling:+.2f}\n"
            f"  -> strategy={tone.strategy}, handoff={tone.handoff_suggested}"
        )
        if tone.template_prefix:
            print(f"  -> prefix: {tone.template_prefix}")
        if tone.handoff_message:
            print(f"  -> handoff: {tone.handoff_message}")


if __name__ == "__main__":
    main()
