# Sumitra Multispecialty Hospital & Research Centre — Real-Time GenAI Chatbot Platform

**Repository:** `Real-time-gen-ai-chatbot-customer-service`  
**Team:** Dhruv Naxine, Toshit Rewatkar, Anshuraj Singh

---

## 🌐 Live Cloud Deployment (Embarko Links)

The project is deployed live on **Embarko** using a two-app cloud architecture:

- **🚀 Live Web Application (React 19 Hospital Portal):**  
  **[https://sumitra-hospital.embarko.app](https://sumitra-hospital.embarko.app)**
- **⚡ Live Cloud API Backend (FastAPI):**  
  **[https://sumitra-hospital-api.embarko.app](https://sumitra-hospital-api.embarko.app)**
  - **Interactive Swagger API Docs:** [https://sumitra-hospital-api.embarko.app/docs](https://sumitra-hospital-api.embarko.app/docs)
  - **Live Health Check Endpoint:** [https://sumitra-hospital-api.embarko.app/health](https://sumitra-hospital-api.embarko.app/health)

---

## What This Project Actually Is

Most customer-support chatbots fail in the real world for predictable reasons: their knowledge freezes the moment product or hospital policies change, they cannot inspect a photo when a user uploads a device label or scan, they hallucinate on medical or scientific questions, and they lose track of context when a frustrated user switches languages or mixes Hinglish with English.

Instead of building six disconnected mini-projects for our internship tasks, we built **one unified, local-first AI platform** deployed as the **Sumitra Multispecialty Hospital & Research Centre** portal. A single FastAPI backend, PostgreSQL database, and FAISS vector core power six specialized modules plus real-time OPD doctor appointment booking:

1. **Task 1 — Dynamic Knowledge Base (Incremental RAG):** Scans local folders (`data/knowledge_sources/sample/`), fingerprints documents with **SHA-256 hashes**, tracks versions in **PostgreSQL**, and updates **FAISS** (`IndexIDMap(IndexFlatIP)`) incrementally. Only new, modified, or deleted file chunks are touched—never rebuilding the whole index from scratch.
2. **Task 2 — Multimodal Vision Assistant:** Accepts images alongside text. Uses **Pillow** for sanitization, local **LLaVA** (via Ollama) to extract visual evidence, **MultimodalEvaluator** to catch missing/blurry photos or brand contradictions, and **MemoryManager** to carry a 6-turn conversation window into RAG retrieval.
3. **Task 3 — Clinical Medical Q&A (NIH MedQuAD):** Indexes **16,343 unique answered medical Q&As** (parsed from 47,441 NIH XML records across 12 agencies from the official [MedQuAD dataset](https://github.com/abachaa/MedQuAD)). Pairs **FAISS dense search + SciPy CSR Okapi BM25** via **Reciprocal Rank Fusion (RRF)** and a **Cross-Encoder reranker** (`ms-marco-MiniLM-L-6-v2`), reaching **91.3% Recall@5**. Includes a 29,227-term UMLS + DistilBERT (`d4data/biomedical-ner-all`) medical entity recognizer, 16-category intent boosting, verbatim extractive mode (zero medical hallucination), and pre-retrieval emergency triage (`108 / 112 / 911`).
4. **Task 4 — arXiv Computer Science Research Expert:** Streams and reservoir-samples **60,000 CS research papers** from the 2.4M records in the official [Cornell University arXiv Kaggle dataset](https://www.kaggle.com/datasets/Cornell-University/arxiv). Supports **KeyBERT + MMR** concept extraction, adaptive explanation depth (`beginner`, `intermediate`, `expert`), ordinal/pronoun follow-up rewriting (*"summarize the second paper"*), interactive **2D PCA → t-SNE paper cluster maps**, and **PyVis concept co-occurrence graphs**.
5. **Task 5 — Sentiment-Aware Support Engine:** Detects `positive`, `neutral`, and `negative` sentiment (`cardiffnlp/twitter-xlm-roberta-base-sentiment` + offline negation-aware lexicon and sarcasm guard), identifies 6 fine-grained support emotions (`frustration`, `anger`, `confusion`, `urgency`, `gratitude`, `handoff_request`), tracks rolling polarity with **EWMA** ($\alpha = 0.5$), adapts tone across 7 policies, and automatically generates a human escalation ticket (`CS-...`) when `negative_streak >= 2`.
6. **Task 6 — Multilingual & Hinglish Assistant:** Supports **English, Hindi (Devanagari), Hinglish (romanized Hindi-English code-mixing), Spanish, and French**. Uses Unicode script checks, a Hinglish lexicon, and `lingua` n-gram language ID weighted with a **3-turn conversation prior** (so short replies like `"no"`, `"ok"`, `"si"` don't flip languages). Masks protected terms (`Sumitra Hospital`, `Neuroplasticity`, `Dopamine Detox`, `BDNF`, `SmartWidget Pro`) before translating through an **English reasoning pivot** (`NLLB-200` / `OPUS-MT`) and resolves foreign-language follow-up pronouns across mid-chat language switches.
7. **Live Hospital OPD Appointment Desk:** Lets patients list doctors (`Doctor 1`–`Doctor 8`), check live time slots, and **book, reschedule, or cancel OPD appointments** either through the interactive web UI or in natural language via the 24x7 Care Assistant chatbot, backed by thread-safe double-booking conflict prevention.

---

## System Architecture at a Glance

```text
┌────────────────────────────────────────────────────────────────────────────┐
│  React 19 Hospital Portal (frontend/ :5173)  OR  Streamlit UI (ui/ :8501)  │
│  [Hospital Home] [Specialties] [Doctors & Appointments] [Clinical Triage]  │
│  [Policies & Guides] [Research Institute] [Multilingual Desk] + [24x7 Bot] │
└─────────────────────────────────────┬──────────────────────────────────────┘
                                      │ REST JSON / Multipart Form-Data
┌─────────────────────────────────────▼──────────────────────────────────────┐
│                        FastAPI Backend (api/main.py :8000)                 │
│  /health  /appointments  /ingestion  /knowledge  /chat/multimodal          │
│  /medical  /arxiv  /sentiment  /feedback  /multilingual                    │
└──┬──────────────────┬────────────────────┬──────────────────┬──────────────┘
   │                  │                    │                  │
┌──▼──────────┐ ┌─────▼────────────────┐ ┌─▼────────────┐ ┌───▼────────────┐
│ Hospital OPD│ │ Tasks 1, 2, 5 & 6    │ │ Task 3       │ │ Task 4         │
│ Appointments│ │ ConversationPipeline │ │ MedicalQABot │ │ ArxivExpert    │
│ Doctors 1-8 │ │ ├─ LanguageDetector  │ │ ├─ Safety    │ │ ├─ Session &   │
│ Slots/Book  │ │ ├─ NLLB/OPUS Pivot   │ │ ├─ Hybrid NER│ │ │  QueryRewrite│
│ Cancel/Sync │ │ ├─ XLM-RoBERTa Sent. │ │ ├─ Intent    │ │ ├─ KeyBERT-MMR │
│             │ │ ├─ EWMA + TonePolicy │ │ └─ Verbatim  │ │ └─ PCA+t-SNE / │
│             │ │ └─ MultimodalRouter  │ │    NIH Ans   │ │    PyVis Graph │
└──────┬──────┘ └──────────┬───────────┘ └──────┬───────┘ └───────┬────────┘
       │                   │                    │                 │
┌──────▼───────────────────▼────────────────────▼─────────────────▼──────────┐
│                     Shared AI & Storage Foundation                         │
│ • PostgreSQL 16 (SQLAlchemy 2.0): Sources, Docs, Chunks, Memory, Metadata  │
│ • Dense Vector Store: FAISS (CPU) IndexIDMap(IndexFlatIP, 384-D MiniLM)    │
│ • Sparse Keyword Engine: Okapi BM25 (SciPy CSR Sparse Matrix)              │
│ • Fusion & Reranking: Reciprocal Rank Fusion (RRF k=60) + Cross-Encoder    │
│ • Local LLM & VLM: Ollama (Mistral 7B / LLaVA) + Graceful Extractive Mode  │
└────────────────────────────────────────────────────────────────────────────┘
```

---

## Official Task Datasets Used

We strictly used the official datasets specified in the internship requirements (`tasks.md`):

| Task | Official Dataset Source | Local Dataset & Index Paths | What Is Indexed |
| :--- | :--- | :--- | :--- |
| **Task 3 (Medical Q&A)** | **NIH MedQuAD Dataset**<br>https://github.com/abachaa/MedQuAD | • Raw XMLs: `data/raw/medquad/` (12 NIH agency folders, 11,274 XML files)<br>• Hybrid Index: `data/domain_indexes/medquad/` | **47,441 raw NIH Q&A pairs** filtered to **16,343 unique active answered Q&As** + **29,227 UMLS gazetteer entities**. |
| **Task 4 (Domain Expert)** | **Cornell University arXiv Dataset**<br>https://www.kaggle.com/datasets/Cornell-University/arxiv | • Raw Archive: `data/raw/arxiv/arxiv.zip`<br>• Processed CS Subset: `data/processed/arxiv_cs_subset.jsonl`<br>• Hybrid Index: `data/domain_indexes/arxiv_cs/` | **60,000 Computer Science (`cs.*`) papers** reservoir-sampled from 2.4M arXiv records (FAISS 384-D + 180,558-term BM25 index). |
| **Task 1 & 2 (Dynamic KB & Multimodal)** | Local Knowledge Sources & Multimodal Demo Images | • Docs: `data/knowledge_sources/sample/`<br>• Demo Images: `demo_images/`<br>• FAISS Index: `data/faiss_indexes/knowledge.index` | Hospital policies, pharmacy/pathology updates, Neuroplasticity & Dopamine Detox clinical guide, and multimodal test images. |
| **Task 5 & 6 (Sentiment & Multilingual)** | Evaluation Benchmarks & Hospital OPD Registry | • Benchmarks: `data/eval/sentiment_cs.jsonl`, `data/eval/multilingual_eval.jsonl`<br>• OPD Registry: `data/hospital/hospital_appointments_dataset.json` | 30 multilingual sentiment/sarcasm test cases, 18 cross-lingual/code-mixed test cases, and 8 OPD doctors with live time slots. |

*(Note: Large raw archives and prebuilt binary vector indexes under `data/raw/`, `data/processed/`, and `data/domain_indexes/` are excluded from Git tracking via `.gitignore` and hosted via Google Drive / rebuilt locally via `scripts/build_medquad_index.py` and `scripts/build_arxiv_index.py`.)*

---

## Quick Start (Local Development)

### 1. Prerequisites
- **Python 3.12+**, **Node.js 18+**, and **PostgreSQL 16** (with a database named `chatbot_db`).
- **Ollama** (optional but recommended for local generative answers):
  ```bash
  ollama pull mistral
  ollama pull llava
  ```
  *(If Ollama or PostgreSQL is offline, every module automatically degrades to extractive/in-memory mode without crashing.)*

### 2. Configure Environment
Copy `.env.example` to `.env` and fill in your local PostgreSQL credentials:
```ini
DB_HOST=localhost
DB_PORT=5432
DB_USER=postgres
DB_PASSWORD=your_db_password_here
DB_NAME=chatbot_db
OLLAMA_BASE_URL=http://localhost:11434
```

### 3. Launch in One Click (Windows)
- **Full React 19 Hospital Portal + FastAPI Backend (Recommended):**
  ```cmd
  startapp.bat
  ```
  *(or `zzrun.bat` — opens FastAPI on `http://127.0.0.1:8000` and the React portal on `http://127.0.0.1:5173`)*
- **Streamlit Multi-Page Dashboard + FastAPI Backend:**
  ```cmd
  run_all.bat
  ```
- **Stop All Running Servers:**
  ```cmd
  zzstop.bat
  ```

---

## Embarko Cloud Architecture Details

Because Embarko containers run inside a **256 MB RAM** envelope without local Ollama or PostgreSQL daemons, we use Embarko's two-app deployment pattern:

| Service | Embarko App ID | Live URL | What It Runs |
| :--- | :--- | :--- | :--- |
| **React 19 Web Portal** (`frontend/`) | `cmwooo5z001wwuk0fcplzod0t` | https://sumitra-hospital.embarko.app | Full Sumitra Hospital UI; automatically routes API requests to `127.0.0.1:8000` locally and `sumitra-hospital-api.embarko.app` in the cloud ([`frontend/src/api.js`](frontend/src/api.js)). |
| **FastAPI Cloud Backend** (`embarko_backend/`) | `cmwooi64t01ufuk0frrxm7o6n` | https://sumitra-hospital-api.embarko.app | Lightweight (~40 MB RAM) FastAPI engine serving SHA-256 KB sync, BM25 RAG over hospital policies & neuroplasticity/dopamine guides, compact MedQuAD (1,200) & arXiv (970) indexes, medical NER & emergency guardrails, 5-language + Hinglish sentiment chat, and persistent OPD appointments in `DATA_DIR`. |

---

## Security & Privacy Highlights

- **Zero Hardcoded Secrets:** All database credentials and environment settings load exclusively through `.env` (`python-dotenv`), which is git-ignored. `.env.example` contains only safe placeholders.
- **100% Local & Open-Weights AI:** No paid OpenAI/Anthropic/Google API keys are required; patient queries and uploaded images stay on-premise via Ollama and local HuggingFace weights.
- **Upload & Input Sanitization:** Image uploads are capped at `5 MB`, verified and re-encoded to RGB JPEG (`<= 2048px`) via Pillow rather than trusting file extensions, and stored using server-generated UUID filenames to prevent path traversal.
- **Clinical Safety Guardrails:** Life-threatening emergency expressions (chest pain, stroke, overdose, self-harm) are intercepted *before* retrieval or LLM generation, and personal medication dosing questions carry mandatory physician disclaimers.
- **Concurrency & XSS Protection:** Incremental ingestion uses PostgreSQL advisory locks (`pg_try_advisory_lock`) per source, appointment booking uses thread-safe mutex locking (`threading.Lock`), and UI entity highlighting HTML-escapes all raw text before rendering badges.

---

## Verification & Benchmarks

Run the full automated test suite (51 unit & integration tests across all 6 tasks and hospital booking):
```bash
.venv\Scripts\python.exe -m pytest tests -q
```

| Benchmark / Suite | Scope | Result |
| :--- | :--- | :--- |
| **Pytest Regression Suite** (`tests/`) | Tasks 1–6 + Hospital OPD Booking | **51 passed, 0 failed** |
| **Task 3 MedQuAD Retrieval Ablation** (`scripts/evaluate_medquad.py`) | 300 lay-language clinical queries | **Recall@5: 91.3%**, **MRR@10: 0.76** (up from 74% BM25-only / 78% Dense-only) |
| **Task 5 Sentiment Evaluation** (`scripts/evaluate_sentiment.py`) | `data/eval/sentiment_cs.jsonl` (`n = 30`) | **Accuracy: 93.33%**, **Macro-F1: 0.9327** |
| **Task 6 Multilingual Evaluation** (`scripts/evaluate_multilingual.py`) | `data/eval/multilingual_eval.jsonl` (`n = 18`) | **Language ID: 100% (18/18)**, **Mixed-Lang: 100% (2/2)** |

---

## Repository Guide & Documentation

- [`examples.md`](examples.md) — Copy-paste demo queries for every module (OPD booking, Neuroplasticity & Dopamine Detox RAG, MedQuAD, Multimodal scan, 5-language Hinglish chat, sentiment escalation, and arXiv research).
- [`understanding.md`](understanding.md) — Plain-English code defense guide explaining why every folder and file exists and how they connect.
- [`tasks.md`](tasks.md) — Official problem statements for Tasks 1 through 6.
