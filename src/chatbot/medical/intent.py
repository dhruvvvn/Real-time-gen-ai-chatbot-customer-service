"""Question-intent (MedQuAD `qtype`) detection with transparent keyword rules.

MedQuAD labels every question with one of 16 question types. If we know the user
is asking about *symptoms*, answers tagged `qtype=symptoms` should be preferred.
Rules (KISS) are used instead of a trained classifier: they are explainable,
need no training data, and reach high precision on this small closed label set.
"""
import re

# Order matters: the first matching rule with the most keyword hits wins.
INTENT_RULES: dict[str, list[str]] = {
    "symptoms": [r"symptom", r"\bsigns?\b", r"how do (i|you) know if", r"what does .* feel like", r"warning signs"],
    "treatment": [r"\btreat", r"\bcure", r"therap", r"medicat", r"\bmanag", r"remed", r"\bdrugs?\b", r"get rid of",
                  r"what can i (take|do)", r"heal"],
    "causes": [r"\bcause", r"why do(es)? (i|people|someone)", r"reason for", r"what leads to", r"triggers?"],
    "exams and tests": [r"diagnos", r"\btests?\b", r"detect", r"screen", r"check for", r"\bexam"],
    "prevention": [r"prevent", r"avoid", r"reduce (the )?risk", r"protect"],
    "outlook": [r"outlook", r"prognosis", r"surviv", r"life expectancy", r"recover", r"\bfatal\b", r"how long .* live"],
    "inheritance": [r"inherit", r"hereditary", r"passed down", r"run in (the )?famil", r"pass .* to (my )?child"],
    "genetic changes": [r"\bgenes?\b", r"genetic change", r"mutation", r"chromosom"],
    "frequency": [r"how common", r"how many people", r"prevalen", r"how rare", r"incidence"],
    "susceptibility": [r"who (is|are) at risk", r"risk factor", r"at risk", r"who gets", r"more likely"],
    "complications": [r"complication", r"lead to other", r"side effects? of (the )?(disease|condition)"],
    "stages": [r"\bstages?\b", r"staging"],
    "research": [r"research", r"clinical trial", r"studies on", r"new treatments? being"],
    "considerations": [r"consider", r"special (needs|precautions)", r"living with"],
    "information": [r"^what (is|are)\b", r"tell me about", r"\bexplain\b", r"\bdefine\b", r"\bmeaning of\b"],
}

QTYPE_LABELS = {
    "information": "General information", "symptoms": "Symptoms", "treatment": "Treatment",
    "causes": "Causes", "exams and tests": "Diagnosis & tests", "prevention": "Prevention",
    "outlook": "Outlook / prognosis", "inheritance": "Inheritance", "genetic changes": "Genetic changes",
    "frequency": "Frequency", "susceptibility": "Who is at risk", "complications": "Complications",
    "stages": "Stages", "research": "Research", "considerations": "Considerations",
    "support groups": "Support groups",
}

_COMPILED = {k: [re.compile(p, re.I) for p in v] for k, v in INTENT_RULES.items()}


def detect_intent(question: str) -> tuple[str, float, list[str]]:
    """Returns (qtype, confidence 0..1, matched_patterns)."""
    q = question.strip()
    best, best_hits = "information", []
    for qtype, patterns in _COMPILED.items():
        hits = [p.pattern for p in patterns if p.search(q)]
        if len(hits) > len(best_hits):
            best, best_hits = qtype, hits
    if not best_hits:
        return "information", 0.3, []
    confidence = min(0.95, 0.6 + 0.15 * len(best_hits))
    return best, confidence, best_hits
