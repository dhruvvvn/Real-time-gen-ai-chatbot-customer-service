# Real-Time GenAI Customer Service Chatbot (Sumitra Hospital Portal)

Built by **Dhruv Naxine** during 5-month AI/ML internship.

Live Demo (Embarko):
- **Web App (Preview Demo):** https://sumitra-hospital-portal.embarko.app

> **Note on the Live Link vs. Local Execution:** The Embarko link above runs inside a lightweight 256 MB RAM cloud container purely as a browser preview demo (using compact datasets and extractive fallbacks). Heavy local models and full indexes — including **Ollama (`llava:latest` for multimodal image reasoning and `mistral:latest`)**, full **PostgreSQL + FAISS** incremental sync, the complete **16,343-record MedQuAD** index, and the full **60,000-paper arXiv CS** index — cannot run inside a 256 MB cloud container. **For full functionality (including real LLaVA image analysis, local LLM generation, and both the React 19 portal and Streamlit interface via `streamlit run ui/app.py`), run this repository locally on your device using `startapp.bat`.**

---

## About the Project

When we were given six separate chatbot tasks for the internship, building six standalone scripts felt like the wrong way to go. In actual customer support or a hospital helpdesk, a person uses one assistant that handles policies, photos, clinical questions, mood changes, and language switches in the same place.

So we put everything into a single application built around **Sumitra Multispecialty Hospital & Research Centre**. One FastAPI backend (`api/main.py`) runs on top of PostgreSQL, FAISS, and local open-source models (no paid API keys required), and connects to both our main React 19 web portal (`frontend/`) and the Streamlit views (`ui/`). On top of the six internship tasks, we also wired in a working OPD doctor appointment booking system (`Doctor 1` to `Doctor 8`) that responds to both normal form clicks and chat messages.

---

## Tasks Implemented (In Order)

### Task 1: Dynamic Knowledge Base
Support policies and manuals change all the time, and re-indexing every document on each edit wastes compute and causes duplicate vectors.
- Scans configured local folders (`data/knowledge_sources/sample/`) for `.txt`, `.md`, `.pdf`, `.html`, and `.json` files.
- Computes SHA-256 hashes per file and compares them against active records in PostgreSQL under an advisory lock (`pg_try_advisory_lock`).
- New files get cleaned, split into 1,000-character chunks (200 overlap), embedded with `sentence-transformers/all-MiniLM-L6-v2` (384-D), and stored in FAISS (`IndexIDMap` over `IndexFlatIP`) using PostgreSQL `chunk.id` as the vector ID.
- Unchanged files are skipped. Modified files mark the old version `superseded`, delete the old IDs from FAISS, and write version `N + 1`. Deleted files are purged from search immediately.
- Main files: `src/chatbot/ingestion/pipeline.py`, `src/chatbot/vectorstore/faiss_store.py`, `src/chatbot/retrieval/retriever.py`, `api/routes/ingestion.py`, `api/routes/knowledge.py`.

### Task 2: Multimodal AI Assistant (Text + Images)
Users often upload a photo of a device label, error light, or report instead of typing out details.
- Validates uploaded files with Pillow (5 MB max, resized to <= 2048 px RGB JPEG) and stores them with generated UUID filenames.
- Runs local `llava:latest` via Ollama to extract visible text, brand/model cues, and blurriness.
- Checks for edge cases before answering: if someone asks "what is this?" with no image attached, or sends a blurry shot, it asks for a clearer picture instead of guessing. If the brand they typed conflicts with the label in the photo, it flags the mismatch.
- Keeps the last 6 conversation turns in PostgreSQL (`MemoryManager`) so follow-up questions keep context without re-uploading the image.
- Main files: `src/chatbot/multimodal/vision.py`, `evaluator.py`, `router.py`, `src/chatbot/memory/manager.py`, `api/routes/multimodal.py`.

### Task 3: Medical Q&A Chatbot (NIH MedQuAD)
Medical questions are high-stakes, so guessing or hallucinating dosage advice is off-limits.
- Built on the official **NIH MedQuAD** dataset (https://github.com/abachaa/MedQuAD): parsed 11,274 XML files (47,441 total Q&As across 12 NIH institutes) into **16,343 unique active answered Q&As**.
- Uses hybrid search combining dense FAISS vectors and a SciPy CSR Okapi BM25 index via Reciprocal Rank Fusion (`k = 60`), followed by a `cross-encoder/ms-marco-MiniLM-L-6-v2` reranker on the top 20 results. On our 300-query test set, Recall@5 went from 74% (BM25) and 78% (dense) up to **91.3%** (MRR@10 = 0.76).
- Extracts `DISEASE`, `SYMPTOM`, `TREATMENT`, and `TEST` entities by merging a 29,227-term UMLS gazetteer with `d4data/biomedical-ner-all` (DistilBERT), and boosts matching question intents across 16 NIH `qtype` categories.
- Defaults to verbatim NIH answers so nothing gets invented. Emergency phrases (chest pain, stroke, overdose, self-harm) bypass retrieval completely and return emergency helpline numbers (`108 / 112 / 911`).
- Main files: `src/chatbot/medical/`, `src/chatbot/domains/hybrid_index.py`, `api/routes/medical.py`.

### Task 4: arXiv Computer Science Domain Expert
Built on the official **Cornell University arXiv** dataset from Kaggle (https://www.kaggle.com/datasets/Cornell-University/arxiv).
- Streams the snapshot zip directly without unpacking gigabytes to disk and uses Algorithm R reservoir sampling to pull **60,000 Computer Science papers** (`cs.AI`, `cs.CL`, `cs.LG`, `cs.CV`, `cs.IR`, `cs.NE`, year >= 2018).
- Reuses the same hybrid FAISS + BM25 + Cross-Encoder engine as Task 3 (180,558 BM25 vocab terms).
- Extracts concepts using corpus TF-IDF and KeyBERT with Maximal Marginal Relevance (MMR), plus regex extraction for datasets, models, and metrics.
- Tracks `focus_papers` per session so follow-ups like "summarize the second paper" or "how does it compare to RNNs?" resolve cleanly, and adjusts explanation depth between `beginner`, `intermediate`, and `expert`.
- Renders 2D PCA-to-t-SNE paper scatter maps, PyVis concept co-occurrence graphs, and yearly concept trends.
- Main files: `src/chatbot/arxiv/`, `scripts/prepare_arxiv_subset.py`, `scripts/build_arxiv_index.py`, `api/routes/arxiv.py`.

### Task 5: Sentiment-Aware Customer Support
A bot that gives the same generic reply to someone complaining for the third time only makes things worse.
- Uses `cardiffnlp/twitter-xlm-roberta-base-sentiment` with an offline 5-language negation-aware lexicon fallback so it still works without model downloads.
- Adds a sarcasm check (catching things like "Great, it broke again!" as `negative`) and detects 6 support emotions: `frustration`, `anger`, `confusion`, `urgency`, `gratitude`, and `handoff_request`.
- Tracks conversation mood over time with an exponentially weighted moving average (`alpha = 0.5`) and consecutive negative streak counter.
- Picks from 7 tone strategies (`escalate`, `apologize`, `acknowledge`, `simplify`, `prioritize`, `warm`, `standard`). Two negative turns in a row or an explicit request for a person generates a human hand-off ticket (`CS-...`).
- Logs thumbs-up/down and 1-5 CSAT ratings inside PostgreSQL `metadata_json`. Reached **93.33% accuracy (0.933 Macro-F1)** on `data/eval/sentiment_cs.jsonl`.
- Main files: `src/chatbot/sentiment/`, `api/routes/sentiment.py`.

### Task 6: Multilingual & Code-Mixed Conversations
Supports **English (`en`)**, **Hindi (`hi`)**, **Hinglish (`hinglish`)**, **Spanish (`es`)**, and **French (`fr`)** in the same conversation.
- Detects language via Devanagari script checks, a Hinglish word list, and `lingua-language-detector`. Short ambiguous replies like `"no"`, `"ok"`, or `"si"` are weighted against the last 3 conversation turns so the language does not flip randomly.
- Masks protected terms (`Sumitra Hospital`, `Neuroplasticity`, `Dopamine Detox`, `BDNF`, `SmartWidget Pro`) and URLs with `__SPAN_i__` placeholders before translating via `facebook/nllb-200-distilled-600M` (or `Helsinki-NLP/opus-mt-*` / Hinglish glossing) into an English reasoning pivot.
- Stores `pivot_en` and tracked entities in conversation metadata so switching languages mid-chat (for example, asking in English and following up with a pronoun in Spanish or Hinglish) still pulls the exact same knowledge chunks before translating the answer back.
- Scored **100% (18/18)** on language identification and **100% (2/2)** on mixed-language segmentation on `data/eval/multilingual_eval.jsonl`.
- Main files: `src/chatbot/multilingual/`, `src/chatbot/conversation/pipeline.py`, `api/routes/multilingual.py`.

### Extra Integration: Hospital OPD Appointments
Patients can list doctors (`Doctor 1` to `Doctor 8`), view available time slots, and book, reschedule, or cancel appointments from the **Doctors & Appointments** page or straight from the 24x7 chat widget. Slot checks run behind a `threading.Lock` to stop double-booking (`src/chatbot/hospital/service.py`, `api/routes/appointments.py`).

---

## How the Pieces Fit Together

```text
React 19 Web Portal (frontend/ :5173)  or  Streamlit UI (ui/ :8501)
                              |
                              v  HTTP / REST
                  FastAPI Backend (api/main.py :8000)
     +----------------+-------+--------+----------------+
     v                v                v                v
Hospital OPD   ConversationPipeline  MedicalQABot   ArxivExpert
(Doctors 1-8)  (Tasks 1, 2, 5, 6)     (Task 3)       (Task 4)
                      |                |                |
                      v                v                v
   PostgreSQL 16 + FAISS (IndexIDMap) + SciPy CSR BM25 + Ollama (Mistral / LLaVA)
```

If Ollama or PostgreSQL is not running locally, the backend degrades cleanly instead of throwing 500 errors: RAG endpoints return top verified passages verbatim, sentiment uses the local lexicon, and chat memory falls back to in-memory storage.

---

## Cloud Deployment Notes (Embarko)

Embarko containers cap RAM at 256 MB and do not run local Ollama or PostgreSQL daemons. To host the portal live without rewriting our local setup, we run two Embarko apps:
1. **`frontend/`** (`https://sumitra-hospital-portal.embarko.app`) — React 19 UI. `frontend/src/api.js` points to `http://127.0.0.1:8000` on localhost and automatically connects to our Embarko cloud API when deployed.
2. **`embarko_backend/`** — Lightweight FastAPI server (~40 MB RAM) using pure-Python BM25 over compact slices of MedQuAD (1,200 records) and arXiv (970 records), SHA-256 knowledge base chunking, safety/NER/sentiment/Hinglish logic, and persistent appointment storage in `DATA_DIR`.

---

## Running Locally

### Requirements
- Python 3.12+, Node.js 18+
- PostgreSQL 16 with a database named `chatbot_db` (optional for basic testing, required for full Task 1 versioning)
- Ollama with `mistral` and `llava` pulled (optional; extractive fallback works without it)

### Setup
1. Copy `.env.example` to `.env` and set your local PostgreSQL credentials (`DB_USER`, `DB_PASSWORD`, `DB_NAME`). Never commit `.env`.
2. Create the virtual environment and install dependencies:
   ```bash
   py -3.12 -m venv .venv
   .venv\Scripts\pip install -r requirements.txt
   ```
3. Initialize the database and seed the default knowledge source (if using PostgreSQL):
   ```bash
   .venv\Scripts\python.exe scripts\init_db.py
   .venv\Scripts\python.exe scripts\seed_sources.py
   .venv\Scripts\python.exe scripts\run_ingestion.py 1
   ```
4. Build domain indexes (if you placed the raw MedQuAD / arXiv datasets under `data/raw/`):
   ```bash
   .venv\Scripts\python.exe scripts\build_medquad_index.py
   .venv\Scripts\python.exe scripts\prepare_arxiv_subset.py
   .venv\Scripts\python.exe scripts\build_arxiv_index.py
   ```

### Starting and Stopping the App (Windows)
The entire platform runs from one launcher:
- **`startapp.bat`** — Clears stale ports, starts Ollama (if installed), launches FastAPI on `http://127.0.0.1:8000`, waits for `/health`, and starts the React portal on `http://127.0.0.1:5173`.
- **`zzstop.bat`** — Stops the local API and frontend processes.
- **`zzhealth.bat`** — Runs a 5-step local check (syntax, Ollama models, PostgreSQL/API health, Task 1 sync, and Task 2 vision flow).

If you want to open the Streamlit dashboards instead of React while the API is running:
```bash
.venv\Scripts\python.exe -m streamlit run ui/app.py
```

---

## Tests & Security Checks

Run the full automated suite (51 tests covering Tasks 1–6 and hospital OPD appointments):
```bash
.venv\Scripts\python.exe -m pytest tests -q
```

Basic security practices in place:
- `.env`, raw archives, local indexes, and private notes are git-ignored; `src/chatbot/config.py` has no hardcoded default password.
- Image uploads are size-capped at 5 MB, verified and re-encoded through Pillow, and saved under UUID names.
- Clinical emergencies are caught deterministically before retrieval or generation.
- Ingestion uses PostgreSQL advisory locks, appointment booking uses `threading.Lock`, and NER badge rendering escapes raw HTML.

---

## Datasets Used

Large raw datasets and binary vector indexes are excluded from Git (see `.gitignore`) and hosted separately on Google Drive for submission:
- **MedQuAD (Task 3):** `data/raw/medquad/` and `data/domain_indexes/medquad/`
- **arXiv CS Subset (Task 4):** `data/processed/arxiv_cs_subset.jsonl` (from `data/raw/arxiv/arxiv.zip`) and `data/domain_indexes/arxiv_cs/`
- **Small Knowledge Base, Demo Images, Eval Sets & OPD Registry:** Included directly in this repository under `data/knowledge_sources/sample/`, `demo_images/`, `data/eval/`, and `data/hospital/`.

---

## Other Docs in This Repo
- [`examples.md`](examples.md) — Sample prompts for every module (appointments, neuroplasticity/dopamine guides, MedQuAD, image scan, multilingual/Hinglish, sentiment escalation, and arXiv).
- [`understanding.md`](understanding.md) — File-by-file breakdown of what each module does and how they connect.
- [`tasks.md`](tasks.md) — Original internship task descriptions (Tasks 1–6).
