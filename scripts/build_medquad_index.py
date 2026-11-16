"""Task 3: build the MedQuAD hybrid index.

Usage:  python scripts/build_medquad_index.py
(Clone first:  git clone --depth 1 https://github.com/abachaa/MedQuAD data/raw/medquad)
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from chatbot.domains.hybrid_index import HybridIndex
from chatbot.domains.paths import MEDQUAD_GAZETTEER, MEDQUAD_INDEX_DIR, MEDQUAD_RAW_DIR
from chatbot.medical.medquad import load_medquad
from chatbot.medical.service import embed_text, record_text


def main():
    if not MEDQUAD_RAW_DIR.exists():
        sys.exit(f"MedQuAD not found at {MEDQUAD_RAW_DIR}.\n"
                 f"Run: git clone --depth 1 https://github.com/abachaa/MedQuAD \"{MEDQUAD_RAW_DIR}\"")
    t0 = time.time()
    print(f"Parsing MedQuAD XML from {MEDQUAD_RAW_DIR} ...")
    records, terms, stats = load_medquad(MEDQUAD_RAW_DIR)
    print(json.dumps(stats, indent=2))
    print(f"Embedding + indexing {len(records)} QA pairs ...")
    HybridIndex.build(MEDQUAD_INDEX_DIR, records, text_fn=record_text, embed_text_fn=embed_text,
                      extra_manifest={"dataset": "MedQuAD", "parse_stats": stats})
    MEDQUAD_GAZETTEER.write_text(json.dumps(terms, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {len(terms)} NER dictionary terms -> {MEDQUAD_GAZETTEER}")
    print(f"Done in {time.time() - t0:.0f}s -> {MEDQUAD_INDEX_DIR}")


if __name__ == "__main__":
    main()
