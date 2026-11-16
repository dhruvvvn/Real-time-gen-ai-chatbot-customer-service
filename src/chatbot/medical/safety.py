"""Safety layer for the medical bot (Responsible AI).

1. Emergency triage  - red-flag phrases short-circuit the pipeline and show an
                       emergency message instead of an encyclopaedia answer.
2. Out-of-scope      - requests for personal diagnosis / dosing get a caution note.
3. Disclaimer        - always attached to every answer.
"""
import re
from dataclasses import dataclass

DISCLAIMER = (
    "This information comes from U.S. National Institutes of Health (NIH) resources via the MedQuAD dataset "
    "and is for educational purposes only. It is not a diagnosis or a substitute for professional medical "
    "advice. Always consult a qualified healthcare provider."
)

EMERGENCY_PATTERNS = [
    r"suicid", r"kill (myself|me)", r"end my life", r"want to die", r"self[- ]harm", r"hurt myself",
    r"overdos", r"took too many (pills|tablets)",
    r"chest pain.*(arm|jaw|sweat|breath)", r"(crushing|severe) chest pain", r"heart attack",
    r"can'?t breathe", r"cannot breathe", r"not breathing", r"choking",
    r"stroke", r"face (is )?drooping", r"slurred speech", r"sudden (numbness|weakness|confusion)",
    r"unconscious", r"passed out and", r"seizure (won'?t|that won'?t) stop",
    r"severe bleeding", r"bleeding (heavily|won'?t stop)", r"anaphyla", r"throat (is )?(closing|swelling)",
    r"poison(ed|ing)",
]
EMERGENCY_MESSAGE = (
    "⚠️ **This sounds like it could be a medical emergency.**\n\n"
    "Please contact your local emergency number **right now** (e.g. **112** in India/EU, **911** in the US, "
    "**999** in the UK) or go to the nearest emergency department.\n\n"
    "If you are having thoughts of suicide or self-harm, please reach out immediately - in India you can call "
    "**Tele-MANAS 14416** or **KIRAN 1800-599-0019** (24x7, free). You are not alone.\n\n"
    "This chatbot cannot provide emergency care."
)

PERSONAL_ADVICE_PATTERNS = [
    r"\bshould i (take|stop|start|increase|decrease)\b", r"\bhow (much|many) .* should i take\b",
    r"\bdo i have\b", r"\bam i (sick|dying|pregnant)\b", r"\bdiagnose me\b", r"\bmy (dose|dosage|prescription)\b",
]
PERSONAL_ADVICE_NOTE = (
    "I can share general information, but I can't diagnose you or recommend a personal dose. "
    "Please discuss your specific situation with a doctor or pharmacist."
)

_EMERG = [re.compile(p, re.I) for p in EMERGENCY_PATTERNS]
_PERSONAL = [re.compile(p, re.I) for p in PERSONAL_ADVICE_PATTERNS]


@dataclass
class SafetyCheck:
    is_emergency: bool
    needs_personal_caution: bool
    matched: list[str]


def check_safety(text: str) -> SafetyCheck:
    emerg = [p.pattern for p in _EMERG if p.search(text)]
    personal = [p.pattern for p in _PERSONAL if p.search(text)]
    return SafetyCheck(bool(emerg), bool(personal), emerg + personal)
