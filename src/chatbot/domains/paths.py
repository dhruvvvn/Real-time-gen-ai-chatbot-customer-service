"""Paths and tunables for the Task 3 / Task 4 domain bots (override via .env)."""
import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[3]

DATA_DIR = Path(os.getenv("DOMAIN_DATA_DIR", PROJECT_ROOT / "data"))
INDEX_DIR = DATA_DIR / "domain_indexes"

# ---- Task 3: MedQuAD
MEDQUAD_RAW_DIR = Path(os.getenv("MEDQUAD_DIR", DATA_DIR / "raw" / "medquad"))
MEDQUAD_INDEX_DIR = INDEX_DIR / "medquad"
MEDQUAD_GAZETTEER = MEDQUAD_INDEX_DIR / "gazetteer.json"
# Below this re-ranker probability the bot says "I don't know" (tuned with scripts/evaluate_medquad.py)
MEDICAL_MIN_CONFIDENCE = float(os.getenv("MEDICAL_MIN_CONFIDENCE", "0.10"))

# ---- Task 4: arXiv
ARXIV_RAW_DIR = Path(os.getenv("ARXIV_DIR", DATA_DIR / "raw" / "arxiv"))
ARXIV_SUBSET_FILE = DATA_DIR / "processed" / "arxiv_cs_subset.jsonl"
ARXIV_INDEX_DIR = INDEX_DIR / "arxiv_cs"
ARXIV_CATEGORIES = os.getenv("ARXIV_CATEGORIES", "cs.AI,cs.CL,cs.LG,cs.CV,cs.IR,cs.NE").split(",")
ARXIV_MIN_YEAR = int(os.getenv("ARXIV_MIN_YEAR", "2018"))
ARXIV_MAX_PAPERS = int(os.getenv("ARXIV_MAX_PAPERS", "60000"))
