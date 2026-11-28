# Architecture & Code Defense Guide (`understanding.md`)

When an examiner or reviewer asks *"Why did you split this into two databases?"* or *"Which file actually handles language switching?"*, this guide gives you the direct, plain-English answer for every folder and file in the project.

---

## 1. Entry Points & Frontends (`frontend/`, `ui/`, `api/`, `embarko_backend/`)

### `frontend/` (React 19 + Vite 7 — Sumitra Hospital Web Portal)
* **Why we built it:** While Streamlit is great for data-science prototypes, a hospital and patient-relations portal looks and feels much more natural as a fast, responsive single-page web application with dark/light mode, top navigation, live doctor slot pickers, and a floating 24x7 Care Assistant drawer.
* **Key files:**
  * [`frontend/src/api.js`](frontend/src/api.js) — Automatically talks to `http://127.0.0.1:8000` when you run locally and switches to `https://sumitra-hospital-api.embarko.app` when hosted on Embarko.
  * [`frontend/src/App.jsx`](frontend/src/App.jsx) — Top navigation shell mounting all seven hospital views plus the floating [`ChatbotWidget.jsx`](frontend/src/components/ChatbotWidget.jsx).
  * [`frontend/src/pages/`](frontend/src/pages/) — `HomePage.jsx`, `DepartmentsPage.jsx`, `DoctorsAppointmentPage.jsx`, `DiagnosticsTriagePage.jsx`, `HealthLibraryPage.jsx`, `MedicalResearchPage.jsx`, and `PatientRelationsPage.jsx`.

### `ui/` (Streamlit Multi-Page Dashboards)
* **Why we kept it:** Tasks 3 and 4 specifically asked for Streamlit views with interactive inspection tools (rank internals, PyVis concept networks, Plotly sentiment timelines, and A/B sentiment toggles). Both `frontend/` and `ui/` talk to the exact same FastAPI backend.

### `api/main.py` & `api/routes/` (Full Local FastAPI Backend)
* **Why FastAPI:** If heavy embedding, NER, and translation models lived inside the UI process, every button click would block or reload weights. Running FastAPI on Uvicorn (`port 8000`) keeps all models warm in memory, validates requests with Pydantic v2 (`api/schemas.py`), and gives us interactive Swagger docs at `/docs`.
* **Route modules:**
  * `api/routes/appointments.py` — List doctors (`Doctor 1`–`Doctor 8`), check slots, book, reschedule, and cancel OPD appointments.
  * `api/routes/ingestion.py` & `knowledge.py` — Task 1 incremental document sync and cited RAG Q&A.
  * `api/routes/multimodal.py` — Task 2 multipart image + text chat with conversation memory.
  * `api/routes/medical.py` — Task 3 MedQuAD clinical Q&A, entity extraction, and safety guardrails.
  * `api/routes/arxiv.py` — Task 4 arXiv CS search, adaptive summaries, follow-up chat, 2D maps, and concept graphs.
  * `api/routes/sentiment.py` — Task 5 sentiment analysis, conversation mood history, and 👍/👎 CSAT feedback.
  * `api/routes/multilingual.py` — Task 6 & unified 5-language + Hinglish conversational endpoint.

### `embarko_backend/main.py` (256 MB-Safe Cloud Backend)
* **Why a dedicated cloud entry point:** Cloud containers on Embarko have a strict 256 MB RAM ceiling and no local Ollama or PostgreSQL server. `embarko_backend/main.py` exposes the exact same REST routes using ~40 MB of RAM via pure-Python Okapi BM25, SHA-256 KB chunking, compact MedQuAD/arXiv slices, deterministic safety/sentiment/Hinglish rules, and persistent `DATA_DIR` appointment storage.

---

## 2. Shared Storage & AI Core (`src/chatbot/`)

### `config.py` & `config/settings.yaml`
* Centralizes every setting (chunk sizes, model names, thresholds, protected terms, and `.env` database variables) into typed Python dataclasses so nothing is hardcoded inside business logic.

### `db/models.py` & `db/engine.py`
* Defines our 7 SQLAlchemy tables: `Source`, `Document`, `Chunk`, `IngestionRun`, `IngestionLog`, `Conversation`, and `Message`.
* **Design choice:** PostgreSQL is our **Single Source of Truth** for document versions, SHA-256 content hashes, audit logs, and chat turns (`metadata_json`). We use SQLite-compatible JSON/Array variants so unit tests (`pytest`) run in-memory without needing a live Postgres daemon.

### `embeddings/encoder.py` & `vectorstore/faiss_store.py`
* `encoder.py` lazily loads `sentence-transformers/all-MiniLM-L6-v2` as a singleton and outputs L2-normalized 384-dimensional vectors (so fast inner product equals exact cosine similarity).
* `faiss_store.py` wraps `faiss.IndexFlatIP(384)` inside `faiss.IndexIDMap`. That 1-to-1 mapping between PostgreSQL `Chunk.id` and the FAISS vector ID is what lets us delete or update single documents in milliseconds without rebuilding the index.

---

## 3. Task-by-Task Core Modules

### Task 1: Incremental Ingestion & RAG (`ingestion/`, `retrieval/`, `generation/`)
* `ingestion/sources/local_files.py` — Scans folders for `.txt`, `.md`, `.pdf`, `.html`, and `.json` files.
* `ingestion/cleaner.py` & `chunker.py` — Strips control noise while preserving technical model codes and splits text into `1000`-character chunks with `200`-character overlap on sentence boundaries.
* `ingestion/pipeline.py` — Acquires a PostgreSQL advisory lock (`pg_try_advisory_lock`), compares scanned SHA-256 hashes against active DB rows, and processes **New**, **Unchanged** (skipped), **Modified** (supersedes old version + prunes old FAISS IDs + indexes version $N+1$), and **Deleted** files transactionally.
* `retrieval/retriever.py` & `generation/generator.py` — Searches FAISS, verifies active chunks in PostgreSQL, and prompts local Ollama `mistral` (or falls back to verbatim retrieved passages if Ollama is offline).

### Task 2: Multimodal Vision & Memory (`multimodal/`, `memory/`)
* `vision.py` — Checks file size (`<= 5 MB`), converts images to RGB JPEG (`<= 2048px`) with Pillow, and asks Ollama `llava` to extract visible text, brands, status lights, and blurriness.
* `evaluator.py` — Catches visually dependent questions missing an image, flags blurry photos for re-upload, and warns when a user's stated brand contradicts visible image labels.
* `memory/manager.py` & `multimodal/router.py` — Joins the last 6 conversation turns with the visual description and retrieved knowledge chunks to answer follow-up questions accurately.

### Tasks 3 & 4: Shared Hybrid Search, MedQuAD & arXiv (`domains/`, `medical/`, `arxiv/`)
* `domains/bm25.py`, `hybrid_index.py`, `reranker.py` — Vectorized SciPy CSR Okapi BM25 + FAISS dense search fused via Reciprocal Rank Fusion ($k=60$) and re-scored on the top 20 candidates by `cross-encoder/ms-marco-MiniLM-L-6-v2`.
* `medical/` (`medquad.py`, `ner.py`, `intent.py`, `safety.py`, `service.py`) — Pre-retrieval emergency triage (`108 / 112 / 911`), hybrid 29,227-term UMLS + DistilBERT (`d4data/biomedical-ner-all`) entity recognition, 16-category intent boosting, and verbatim NIH answers.
* `arxiv/` (`dataset.py`, `extraction.py`, `service.py`) — 60,000 CS papers, TF-IDF + KeyBERT-MMR keyphrases, ordinal/pronoun query rewriting, Beginner/Intermediate/Expert explanations, PCA → t-SNE 2D maps, and PyVis co-occurrence graphs.

### Tasks 5 & 6: Sentiment, Multilingual Pivot & Appointments (`sentiment/`, `multilingual/`, `conversation/`, `hospital/`)
* `sentiment/` (`lexicon.py`, `analyzer.py`, `tracker.py`, `policy.py`) — `twitter-xlm-roberta-base-sentiment` + negation/sarcasm rules, 6 support emotions, EWMA mood tracking, 7 tone policies, and automatic `CS-...` human escalation tickets on 2+ consecutive negative turns.
* `multilingual/` (`detector.py`, `translator.py`, `context.py`) — Script + Hinglish + `lingua` language ID with a 3-turn Bayesian conversation prior, protected-span masking (`__SPAN_i__`), NLLB-200 / OPUS-MT translation to an English reasoning pivot, and cross-lingual pronoun rewriting.
* `conversation/pipeline.py` — Chains Task 6 language pivot, Task 5 sentiment tone adaptation, Task 2 multimodal RAG, and output localization into one clean pipeline.
* `hospital/service.py` — Thread-safe doctor registry (`Doctor 1`–`Doctor 8`) and natural-language appointment booking, rescheduling, cancellation, and status lookup.
