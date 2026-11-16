"""Multilingual sentiment lexicons and customer-service emotion cues.

Used for two purposes:
1. Offline fallback classifier when the transformer model cannot be loaded.
2. Emotion / sarcasm / hand-off cue detection layered on top of the model
   (the 3-class model alone cannot tell "frustrated" from "confused").

Languages: English, Hindi (Devanagari), Hinglish (romanized Hindi), Spanish, French.
"""
import re

POSITIVE_WORDS = {
    # English
    "good", "great", "excellent", "awesome", "amazing", "perfect", "love", "loved", "like", "happy",
    "glad", "thanks", "thank", "helpful", "wonderful", "fantastic", "nice", "works", "working", "solved",
    "fixed", "resolved", "appreciate", "brilliant", "satisfied", "smooth", "easy", "best", "cool", "super",
    # Hinglish
    "accha", "achha", "acha", "badhiya", "badiya", "mast", "shukriya", "dhanyavaad", "dhanyavad", "khush",
    "sahi", "zabardast", "shandaar",
    # Hindi (Devanagari)
    "अच्छा", "बढ़िया", "धन्यवाद", "शुक्रिया", "खुश", "शानदार", "सही",
    # Spanish
    "bueno", "buena", "excelente", "genial", "perfecto", "gracias", "encanta", "feliz", "contento",
    "contenta", "útil", "util", "maravilloso", "funciona", "resuelto", "fantástico", "increíble",
    # French
    "bon", "bonne", "excellent", "génial", "genial", "parfait", "merci", "content", "contente", "heureux",
    "utile", "super", "fonctionne", "résolu", "formidable", "magnifique",
}

NEGATIVE_WORDS = {
    # English
    "bad", "terrible", "awful", "horrible", "worst", "hate", "angry", "annoyed", "annoying", "frustrated",
    "frustrating", "useless", "broken", "broke", "disappointed", "disappointing", "poor", "slow", "problem",
    "issue", "fail", "failed", "failing", "error", "wrong", "defective", "damaged", "waste",
    "ridiculous", "unacceptable", "pathetic", "scam", "refund", "sucks", "stupid", "rubbish", "garbage",
    "dead", "stopped", "crash", "crashes", "crashed", "fed", "upset", "confusing",
    # Hinglish
    "bakwas", "bekar", "bekaar", "kharab", "ganda", "pareshan", "pareshaan", "gussa", "bura", "faltu",
    "ghatiya", "tuta", "toota", "dikkat", "problem",
    # Hindi (Devanagari)
    "खराब", "बेकार", "बकवास", "परेशान", "गुस्सा", "बुरा", "घटिया", "दिक्कत", "समस्या", "टूटा",
    # Spanish
    "malo", "mala", "terrible", "horrible", "peor", "odio", "enojado", "enojada", "molesto", "molesta",
    "frustrado", "frustrada", "inútil", "inutil", "roto", "rota", "decepcionado", "decepcionada",
    "problema", "error", "fallo", "falla", "defectuoso", "basura", "inaceptable", "lento", "estafa",
    # French
    "mauvais", "mauvaise", "terrible", "horrible", "pire", "déteste", "deteste", "fâché", "fache",
    "énervé", "enerve", "frustré", "frustre", "inutile", "cassé", "casse", "déçu", "decu", "problème",
    "probleme", "erreur", "panne", "défectueux", "nul", "nulle", "inacceptable", "lent", "arnaque",
}

NEGATORS = {
    "not", "no", "never", "dont", "don't", "doesnt", "doesn't", "didnt", "didn't", "isnt", "isn't",
    "wasnt", "wasn't", "cant", "can't", "cannot", "won't", "wont", "nothing", "hardly",
    "nahi", "nahin", "na", "mat", "नहीं", "ना", "मत",
    "nunca", "jamás", "jamas", "tampoco", "ni",
    "pas", "jamais", "ne", "n'", "rien", "aucun",
}

INTENSIFIERS = {
    "very", "really", "so", "extremely", "totally", "absolutely", "super", "too",
    "bahut", "bohot", "bahot", "ekdum", "बहुत", "muy", "demasiado", "très", "tres", "vraiment", "trop",
}

# --- customer-service emotion cues (regex, case-insensitive) -------------------------------
EMOTION_PATTERNS: dict[str, list[str]] = {
    "frustration": [
        r"\bstill (not|doesn'?t|isn'?t|won'?t|no)\b", r"\b(again|once more)\b.*\b(not|broke|fail)",
        r"\b(second|third|fourth|2nd|3rd|4th|\d+(st|nd|rd|th)) time\b", r"\bfed up\b", r"\bsick of\b",
        r"\btired of\b", r"\bkeeps? (failing|crashing|breaking|happening)\b", r"\bwaste of (time|money)\b",
        r"\bnothing works\b", r"\bfor (days|weeks|hours)\b",
        r"\bphir se\b", r"\babhi bhi nahi\b", r"\bkitni baar\b", r"\bpareshan\b", r"\bthak gaya\b",
        r"फिर से", r"अभी भी नहीं", r"कितनी बार", r"परेशान",
        r"\botra vez\b", r"\bsigue sin\b", r"\btodav[ií]a no\b", r"\bharto\b", r"\bharta\b", r"\bya van\b",
        r"\bencore une fois\b", r"\btoujours pas\b", r"\bj'en ai marre\b", r"\bmarre\b",
    ],
    "anger": [
        r"\b(angry|furious|outraged|livid|pissed)\b", r"\bworst\b", r"\bunacceptable\b", r"\bpathetic\b",
        r"\bscam\b", r"\bridiculous\b", r"\bdisgusting\b", r"\bhate\b", r"\bgarbage\b", r"\brubbish\b",
        r"\bwtf\b", r"\bdamn\b", r"\bterrible service\b", r"\bsue\b",
        r"\bgussa\b", r"\bbakwas\b", r"\bghatiya\b", r"गुस्सा", r"बकवास", r"घटिया",
        r"\b(enojad[oa]|furios[oa]|indignad[oa])\b", r"\binaceptable\b", r"\bestafa\b", r"\bpésimo\b",
        r"\b(furieux|furieuse|énervée?|fâchée?)\b", r"\binacceptable\b", r"\barnaque\b", r"\bnul\b",
    ],
    "confusion": [
        r"\b(confused|confusing|unclear)\b", r"\bdon'?t (understand|get it)\b", r"\bwhat do you mean\b",
        r"\bnot sure (how|what|if)\b", r"\bhow (do|does|can) i\b", r"\bmakes no sense\b",
        r"\bsamajh (nahi|nahin|nhi)\b", r"\bkaise (karu|karun|karein|kare)\b", r"समझ नहीं", r"कैसे करूँ",
        r"\bno entiendo\b", r"\bconfundid[oa]\b", r"\bc[oó]mo (hago|puedo)\b",
        r"\bje ne comprends pas\b", r"\bje comprends pas\b", r"\bconfus(e)?\b", r"\bcomment (faire|puis-je)\b",
    ],
    "urgency": [
        r"\burgent(ly)?\b", r"\basap\b", r"\bimmediately\b", r"\bright now\b", r"\bemergency\b",
        r"\bas soon as possible\b", r"\btoday\b.*\bneed\b", r"\bdeadline\b",
        r"\bjaldi\b", r"\babhi\b.*\bchahiye\b", r"\bturant\b", r"जल्दी", r"तुरंत",
        r"\burgente\b", r"\binmediatamente\b", r"\bya mismo\b", r"\blo antes posible\b",
        r"\burgent\b", r"\bimmédiatement\b", r"\btout de suite\b", r"\bau plus vite\b",
    ],
    "gratitude": [
        r"\bthank(s| you)\b", r"\bappreciate\b", r"\bgrateful\b", r"\bthat helped\b", r"\bperfect\b",
        r"\bshukriya\b", r"\bdhanya?vaa?d\b", r"धन्यवाद", r"शुक्रिया",
        r"\bgracias\b", r"\bagradezco\b", r"\bmerci\b", r"\bje vous remercie\b",
    ],
    "handoff_request": [
        r"\b(talk|speak|chat) (to|with) (a |an )?(human|person|agent|representative|manager|someone real)\b",
        r"\b(human|live) agent\b", r"\bcustomer care\b", r"\bcall me\b", r"\breal person\b",
        r"\binsaan se baat\b", r"\bagent se baat\b", r"इंसान से बात",
        r"\bhablar con (una persona|un agente|un humano)\b", r"\bparler (à|a) (quelqu'un|un humain|un agent|une personne)\b",
    ],
}

# Sarcasm / ironic praise around a complaint ("great, it broke again").
SARCASM_PATTERNS = [
    r"\b(great|wonderful|fantastic|perfect|awesome|lovely|nice),?\s+(it|this|now|just|another)\b.*\b(broke|broken|crash|fail|stopped|again|not)\b",
    r"\bjust (great|perfect|wonderful)\b", r"\byeah,? right\b", r"\bthanks for nothing\b",
    r"\blove (how|that) it (never|doesn'?t|keeps|always)\b", r"\bso helpful\b.*\b(not|never)\b",
    r"\bqu[eé] bien\b.*\b(otra vez|no funciona)\b", r"\bsuper\b.*\b(encore|toujours pas)\b",
    r"\bwah\b.*\b(phir se|kharab)\b",
]

COMPILED_EMOTIONS = {k: [re.compile(p, re.I) for p in v] for k, v in EMOTION_PATTERNS.items()}
COMPILED_SARCASM = [re.compile(p, re.I) for p in SARCASM_PATTERNS]
