"""Task 5 - Sentiment-driven response policy.

Maps (current sentiment, conversation trend) -> a ToneDirective:
    instruction      appended to the LLM system prompt (generative mode)
    template_prefix  deterministic opening sentence used when the LLM is offline
    handoff          human-agent escalation offer for persistent / severe frustration

Policy table (first matching row wins):
    negative AND (streak >= N OR worsening+rolling<-0.3 OR explicit human request)   -> escalate
    negative AND (intensity >= high OR anger)                                          -> apologize
    negative                                                                           -> acknowledge
    confusion                                                                          -> simplify
    urgency                                                                            -> prioritize
    positive                                                                           -> warm
    otherwise                                                                          -> standard
Confusion / urgency also act as modifiers on top of the negative strategies.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

from chatbot.config import settings
from chatbot.sentiment.analyzer import SentimentResult
from chatbot.sentiment.tracker import SentimentTrend

INSTRUCTIONS = {
    "escalate": (
        "The customer is repeatedly frustrated. Start with a sincere, specific apology (one sentence), "
        "acknowledge that previous attempts did not solve the problem, give at most 3 short numbered steps, "
        "and clearly offer to connect them with a human support agent."
    ),
    "apologize": (
        "The customer is upset. Begin with a brief, genuine apology and empathy (one sentence, no clichés), "
        "then give clear numbered steps. Be calm, concise and solution-focused. Do not be defensive."
    ),
    "acknowledge": (
        "The customer is mildly dissatisfied. Acknowledge the problem in one short sentence, then give clear, "
        "practical steps."
    ),
    "simplify": (
        "The customer seems confused. Use very simple language, explain one step at a time, avoid jargon, "
        "and end by asking if that step worked."
    ),
    "prioritize": (
        "The customer is in a hurry. Put the fastest fix first, skip pleasantries, keep it very short."
    ),
    "warm": (
        "The customer is positive. Reply warmly and briefly, match their friendly tone, answer the question, "
        "and offer further help in one short sentence. Do not over-explain."
    ),
    "standard": "Reply in a clear, concise, professional and friendly tone.",
}

PREFIXES = {
    "escalate": "I'm really sorry this is still not resolved - I understand how frustrating that is.",
    "apologize": "I'm sorry you're dealing with this. Let's get it fixed.",
    "acknowledge": "I understand the problem - here's what should help.",
    "simplify": "No worries - let's go through it one step at a time.",
    "prioritize": "Here's the quickest fix:",
    "warm": "Glad to help! 😊",
    "standard": "",
}

MODIFIER_INSTRUCTIONS = {
    "confusion": " Keep the language simple and explain one step at a time.",
    "urgency": " Put the fastest fix first.",
}

HANDOFF_TEMPLATE = (
    "If you'd prefer, I can connect you with a human support agent. "
    "Your reference number is **{ticket}**."
)


@dataclass
class ToneDirective:
    strategy: str = "standard"
    instruction: str = INSTRUCTIONS["standard"]
    template_prefix: str = ""
    handoff_suggested: bool = False
    handoff_message: str | None = None
    modifiers: list[str] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def ticket_reference(conversation_id: str | None) -> str:
    return f"CS-{(conversation_id or 'local').replace('-', '')[:8].upper()}"


def decide_tone(
    result: SentimentResult | None,
    trend: SentimentTrend | None = None,
    conversation_id: str | None = None,
    escalation_streak: int | None = None,
    high_intensity: float | None = None,
) -> ToneDirective:
    if result is None:
        return ToneDirective()
    trend = trend or SentimentTrend()
    streak_needed = escalation_streak or settings.sentiment.escalation_streak
    high = high_intensity if high_intensity is not None else settings.sentiment.high_intensity
    emotions = set(result.emotions)
    reasons: list[str] = []

    if result.label == "negative":
        if trend.negative_streak >= streak_needed:
            reasons.append(f"negative_streak={trend.negative_streak}")
        if trend.trend == "worsening" and trend.rolling < -0.3:
            reasons.append("worsening_trend")
        if "handoff_request" in emotions:
            reasons.append("explicit_handoff_request")
        if reasons:
            strategy = "escalate"
        elif result.intensity >= high or "anger" in emotions:
            strategy = "apologize"
            reasons.append("high_intensity" if result.intensity >= high else "anger")
        else:
            strategy = "acknowledge"
            reasons.append("mild_negative")
    elif "handoff_request" in emotions:
        strategy, reasons = "escalate", ["explicit_handoff_request"]
    elif "confusion" in emotions:
        strategy, reasons = "simplify", ["confusion"]
    elif "urgency" in emotions:
        strategy, reasons = "prioritize", ["urgency"]
    elif result.label == "positive":
        strategy, reasons = "warm", ["positive"]
    else:
        strategy, reasons = "standard", ["neutral"]

    modifiers = [m for m in ("confusion", "urgency") if m in emotions and strategy in ("escalate", "apologize", "acknowledge")]
    instruction = INSTRUCTIONS[strategy] + "".join(MODIFIER_INSTRUCTIONS[m] for m in modifiers)
    handoff = strategy == "escalate"
    return ToneDirective(
        strategy=strategy,
        instruction=instruction,
        template_prefix=PREFIXES[strategy],
        handoff_suggested=handoff,
        handoff_message=HANDOFF_TEMPLATE.format(ticket=ticket_reference(conversation_id)) if handoff else None,
        modifiers=modifiers,
        reasons=reasons,
    )
