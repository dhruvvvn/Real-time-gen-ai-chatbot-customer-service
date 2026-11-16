"""Pytest configuration for Tasks 1-6.

Pre-imports `faiss` before `scipy`/`sklearn` so Windows SWIG DLL initialization
never collides with OpenMP threadpools, and defaults `HF_HUB_OFFLINE=1` so tests
never hang on external network retries.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("MEDICAL_NER_DISABLE_MODEL", "1")

ROOT = Path(__file__).resolve().parents[1]
for p in (str(ROOT / "src"), str(ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

import faiss  # noqa: F401,E402
