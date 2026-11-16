"""Information extraction for scientific abstracts (Task 4).

1. Corpus-level keyphrases (build time, all papers) - TF-IDF over 1-3 word
   n-grams; top-weighted phrases per abstract become the paper's *concepts*.
   Fast (seconds for 60k docs) and needs no labelled data.
2. KeyBERT-style keyphrases (query time, one paper) - candidate n-grams are
   embedded with the same sentence-transformer and selected with Maximal
   Marginal Relevance (relevant to the paper but not redundant with each other).
3. Pattern-based extraction of *contributions*, *methods/models*, *datasets*
   and *metrics* ("we propose X", "on the ImageNet dataset", "F1 of 92.1").
"""
import re
from collections import Counter

import numpy as np
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer

ACADEMIC_STOP = set(ENGLISH_STOP_WORDS) | {
    "paper", "propose", "proposed", "approach", "method", "methods", "results", "result", "show", "shows",
    "based", "new", "novel", "using", "use", "used", "work", "problem", "task", "tasks", "model", "models",
    "performance", "state", "art", "existing", "different", "experiments", "experimental", "demonstrate",
    "present", "study", "framework", "data", "large", "significantly", "achieve", "achieves", "propose",
    "introduce", "previous", "recent", "recently", "high", "low", "better", "improve", "improves", "improved",
    "effective", "efficient", "able", "furthermore", "moreover", "provide", "paper", "address", "challenging",
    "important", "key", "set", "real", "world", "outperforms", "extensive", "code", "available", "github",
    "com", "https", "http", "www", "et", "al", "conduct", "various", "multiple", "number", "terms", "way",
    "specifically", "particular", "given", "allows", "enables", "make", "makes", "making", "named", "called",
}

_SENT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9])")
_PROPOSE = re.compile(r"\b(?:we|this paper|this work|in this paper,? we)\s+(?:propose|present|introduce|develop|"
                      r"design|describe)\s+(?:a|an|the)?\s*([^.;:]{5,140})", re.I)
_NAMED_MODEL = re.compile(r"\b([A-Z][A-Za-z0-9]*(?:-[A-Za-z0-9]+)*[A-Z0-9][A-Za-z0-9\-]*)\b")
_DATASET = re.compile(r"\b(?:on|using|across)\s+(?:the\s+)?([A-Z][\w\-]*(?:\s[A-Z0-9][\w\-]*){0,3})\s+"
                      r"(?:dataset|datasets|benchmark|benchmarks|corpus|corpora)\b")
_METRIC = re.compile(r"\b(accuracy|F1(?:[- ]score)?|BLEU|ROUGE(?:-[L12])?|mAP|AUC|perplexity|top-1|top-5|"
                     r"precision|recall|WER|IoU|FID)\b[^.]{0,40}?(\d+(?:\.\d+)?\s?%?)", re.I)
KNOWN_DATASETS = {"ImageNet", "COCO", "CIFAR-10", "CIFAR-100", "MNIST", "SQuAD", "GLUE", "SuperGLUE", "WMT",
                  "Penn Treebank", "WikiText", "MS MARCO", "Natural Questions", "HotpotQA", "MMLU", "GSM8K",
                  "Cityscapes", "KITTI", "LibriSpeech", "Atari", "MuJoCo", "OpenAI Gym", "VQA", "Visual Genome",
                  "CelebA", "Pascal VOC", "ADE20K", "HumanEval", "BEIR", "CNN/DailyMail", "XSum", "SST-2", "IMDB"}
_ACRONYM_STOP = {"We", "In", "The", "This", "Our", "To", "For", "A", "An", "However", "Finally", "It", "These",
                 "AI", "ML", "NLP", "CV", "SOTA", "I", "II", "III", "IV", "Moreover", "First", "Second"}


def sentences(text: str) -> list[str]:
    return [s.strip() for s in _SENT.split(text) if len(s.strip()) > 20]


def _clean_phrase(p: str) -> str:
    return re.sub(r"\s+", " ", p).strip(" ,.;:()")


def build_corpus_keyphrases(texts: list[str], top_n: int = 8, max_features: int = 200_000,
                            max_df: float = 0.05) -> list[list[str]]:
    """Top-`top_n` TF-IDF phrases per document (prefers 2-3 word phrases).
    max_df=0.05 drops phrases in >5% of papers (too generic to be a concept)."""
    vec = TfidfVectorizer(ngram_range=(1, 3), stop_words=list(ACADEMIC_STOP), min_df=3, max_df=max_df,
                          max_features=max_features, sublinear_tf=True,
                          token_pattern=r"(?u)\b[a-zA-Z][a-zA-Z0-9\-]+\b")
    X = vec.fit_transform(texts).tocsr()
    vocab = np.array(vec.get_feature_names_out())
    ngram_len = np.array([v.count(" ") + 1 for v in vocab])
    bonus = np.where(ngram_len >= 2, 1.35, 1.0)            # multi-word concepts are more informative
    out = []
    for i in range(X.shape[0]):
        row = X.getrow(i)
        if row.nnz == 0:
            out.append([])
            continue
        scores = row.data * bonus[row.indices]
        order = row.indices[np.argsort(-scores)]
        chosen: list[str] = []
        for t in vocab[order]:
            if " " not in t and len(t) < 5:                  # short single words are rarely concepts
                continue
            if any(t in c or c in t for c in chosen):        # drop sub/super-string duplicates
                continue
            chosen.append(t)
            if len(chosen) == top_n:
                break
        out.append(chosen)
    return out


def keybert_keyphrases(text: str, top_n: int = 8, diversity: float = 0.5) -> list[tuple[str, float]]:
    """KeyBERT re-implemented on our encoder: embed doc + candidate n-grams, pick with MMR."""
    from sklearn.feature_extraction.text import CountVectorizer
    from chatbot.embeddings.encoder import encoder

    try:
        cv = CountVectorizer(ngram_range=(1, 3), stop_words=list(ACADEMIC_STOP),
                             token_pattern=r"(?u)\b[a-zA-Z][a-zA-Z0-9\-]+\b").fit([text])
    except ValueError:
        return []
    cands = list(cv.get_feature_names_out())
    if not cands:
        return []
    doc_vec = encoder.encode(text)
    cand_vecs = encoder.encode(cands)
    sim_doc = cand_vecs @ doc_vec
    sim_cc = cand_vecs @ cand_vecs.T
    picked = [int(np.argmax(sim_doc))]
    remaining = set(range(len(cands))) - set(picked)
    while remaining and len(picked) < top_n:
        rem = list(remaining)
        mmr = (1 - diversity) * sim_doc[rem] - diversity * sim_cc[np.ix_(rem, picked)].max(axis=1)
        best = rem[int(np.argmax(mmr))]
        picked.append(best)
        remaining.discard(best)
    return [(cands[i], round(float(sim_doc[i]), 3)) for i in picked]


def extract_info(title: str, abstract: str) -> dict:
    text = f"{title}. {abstract}"
    contributions = [_clean_phrase(m.group(1)) for m in _PROPOSE.finditer(abstract)][:3]
    datasets = {d for d in KNOWN_DATASETS if re.search(rf"\b{re.escape(d)}\b", text)}
    datasets |= {_clean_phrase(m.group(1)) for m in _DATASET.finditer(text)}
    named = Counter(m.group(1) for m in _NAMED_MODEL.finditer(text))
    models = [w for w, _ in named.most_common() if w not in _ACRONYM_STOP and w not in datasets
              and (sum(c.isupper() for c in w) >= 2 or any(c.isdigit() for c in w)) and len(w) <= 25][:8]
    metrics = [f"{m.group(1)} {m.group(2)}".strip() for m in _METRIC.finditer(abstract)][:5]
    return {"contributions": contributions, "models_methods": models,
            "datasets": sorted(datasets)[:8], "metrics": metrics}


def centroid_summary(text: str, max_sentences: int = 3) -> list[str]:
    """Extractive fallback summary: sentences closest to the abstract's embedding centroid
    (+ small bonus for the first sentence, which usually states the problem)."""
    from chatbot.embeddings.encoder import encoder

    sents = sentences(text)
    if len(sents) <= max_sentences:
        return sents
    vecs = encoder.encode(sents)
    centroid = vecs.mean(axis=0)
    centroid /= np.linalg.norm(centroid) + 1e-9
    scores = vecs @ centroid
    scores[0] += 0.05
    keep = sorted(np.argsort(-scores)[:max_sentences])
    return [sents[i] for i in keep]
