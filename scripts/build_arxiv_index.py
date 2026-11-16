"""Task 4: build the arXiv-CS hybrid index (+ per-paper concepts).

Usage:  python scripts/prepare_arxiv_subset.py   (once, streams the 5.6 GB snapshot)
        python scripts/build_arxiv_index.py
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from chatbot.arxiv.extraction import build_corpus_keyphrases
from chatbot.arxiv.service import embed_text, record_text
from chatbot.domains.hybrid_index import HybridIndex
from chatbot.domains.paths import ARXIV_INDEX_DIR, ARXIV_SUBSET_FILE


def main():
    if not ARXIV_SUBSET_FILE.exists():
        sys.exit(f"{ARXIV_SUBSET_FILE} missing - run scripts/prepare_arxiv_subset.py first.")
    t0 = time.time()
    with open(ARXIV_SUBSET_FILE, encoding="utf-8") as f:
        papers = [json.loads(line) for line in f]
    print(f"Loaded {len(papers):,} papers. Extracting concepts (TF-IDF keyphrases) ...")
    concepts = build_corpus_keyphrases([f"{p['title']}. {p['abstract']}" for p in papers])
    for p, c in zip(papers, concepts):
        p["concepts"] = c
    print(f"  done in {time.time() - t0:.0f}s. Example: {papers[0]['title'][:60]} -> {papers[0]['concepts']}")
    print("Embedding + indexing ...")
    HybridIndex.build(ARXIV_INDEX_DIR, papers, text_fn=record_text, embed_text_fn=embed_text, batch_size=256,
                      extra_manifest={"dataset": "arXiv metadata (Kaggle, Cornell University)",
                                      "subset_file": str(ARXIV_SUBSET_FILE.name)})
    print(f"Done in {time.time() - t0:.0f}s -> {ARXIV_INDEX_DIR}")


if __name__ == "__main__":
    main()
