"""Task 5 - Conversation-level sentiment tracking.

Turns a sequence of per-turn polarities into:
    rolling          exponentially-weighted mean polarity (recent turns matter more)
    trend            improving | stable | worsening
    negative_streak  consecutive negative user turns ending with the current one
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass
class SentimentTrend:
    turns: int = 0
    rolling: float = 0.0
    trend: str = "stable"
    negative_streak: int = 0
    history: list[float] = field(default_factory=list)
    labels: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["rolling"] = round(self.rolling, 4)
        d["history"] = [round(x, 4) for x in self.history]
        return d


def compute_trend(polarities: list[float], labels: list[str], window: int = 6, alpha: float = 0.5) -> SentimentTrend:
    pol = list(polarities)[-window:]
    lab = list(labels)[-window:]
    if not pol:
        return SentimentTrend()

    rolling = pol[0]
    for p in pol[1:]:
        rolling = alpha * p + (1 - alpha) * rolling

    trend = "stable"
    if len(pol) >= 2:
        recent = pol[-2:] if len(pol) >= 4 else pol[-1:]
        earlier = pol[-4:-2] if len(pol) >= 4 else pol[:-1]
        delta = sum(recent) / len(recent) - sum(earlier) / len(earlier)
        if delta >= 0.3:
            trend = "improving"
        elif delta <= -0.3:
            trend = "worsening"

    streak = 0
    for label in reversed(lab):
        if label != "negative":
            break
        streak += 1

    return SentimentTrend(turns=len(polarities), rolling=rolling, trend=trend,
                          negative_streak=streak, history=pol, labels=lab)
