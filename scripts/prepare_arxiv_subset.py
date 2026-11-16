"""Task 4 step 1: stream the 5.6 GB arXiv metadata snapshot and keep a CS subset.

The Kaggle file is JSON-lines (one paper per line, metadata + abstract, no PDFs).
We read it *directly from the zip*, line by line - memory stays ~constant.
Filter: primary category in ARXIV_CATEGORIES and first version >= ARXIV_MIN_YEAR.
Then reservoir-sample ARXIV_MAX_PAPERS papers (seeded -> reproducible) so the
index fits a laptop while staying representative across years/categories.

Usage:  python scripts/prepare_arxiv_subset.py
Download: https://www.kaggle.com/datasets/Cornell-University/arxiv  -> data/raw/arxiv/arxiv.zip
"""
import io
import json
import os
import random
import sys
import time
import zipfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from chatbot.arxiv.dataset import normalize_paper, paper_year
from chatbot.domains.paths import (ARXIV_CATEGORIES, ARXIV_MAX_PAPERS, ARXIV_MIN_YEAR, ARXIV_RAW_DIR,
                                   ARXIV_SUBSET_FILE)


def open_snapshot():
    zip_path = ARXIV_RAW_DIR / "arxiv.zip"
    json_path = ARXIV_RAW_DIR / "arxiv-metadata-oai-snapshot.json"
    if json_path.exists():
        return open(json_path, encoding="utf-8")
    if zip_path.exists():
        z = zipfile.ZipFile(zip_path)
        return io.TextIOWrapper(z.open("arxiv-metadata-oai-snapshot.json"), encoding="utf-8")
    sys.exit(f"arXiv snapshot not found in {ARXIV_RAW_DIR}. Download it from Kaggle first.")


def main():
    rng = random.Random(42)
    wanted = set(ARXIV_CATEGORIES)
    reservoir, seen, scanned, t0 = [], 0, 0, time.time()
    with open_snapshot() as f:
        for line in f:
            scanned += 1
            if scanned % 250_000 == 0:
                print(f"  scanned {scanned:,} papers, {seen:,} matched ({time.time() - t0:.0f}s)", flush=True)
            raw = json.loads(line)
            cats = (raw.get("categories") or "").split()
            if not cats or cats[0] not in wanted or paper_year(raw) < ARXIV_MIN_YEAR:
                continue
            if raw.get("abstract") is None or "withdrawn" in (raw.get("comments") or "").lower():
                continue
            seen += 1
            if len(reservoir) < ARXIV_MAX_PAPERS:
                reservoir.append(raw)
            else:
                j = rng.randrange(seen)          # reservoir sampling (Algorithm R)
                if j < ARXIV_MAX_PAPERS:
                    reservoir[j] = raw
    papers = sorted((normalize_paper(r) for r in reservoir), key=lambda p: p["id"])
    ARXIV_SUBSET_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(ARXIV_SUBSET_FILE, "w", encoding="utf-8") as out:
        for p in papers:
            out.write(json.dumps(p, ensure_ascii=False) + "\n")
    print(f"Scanned {scanned:,}; {seen:,} matched {sorted(wanted)} since {ARXIV_MIN_YEAR}; "
          f"kept {len(papers):,} -> {ARXIV_SUBSET_FILE} ({time.time() - t0:.0f}s)")


if __name__ == "__main__":
    main()
