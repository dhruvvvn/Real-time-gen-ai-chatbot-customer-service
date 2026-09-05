# Architecture & Code Defense Guide (Understanding The Project)

This document is designed to help you present and defend your project. For every important file in the codebase, it explains **why it exists** (the design choice), **what it actually does**, and **how it connects** to the rest of the system. 

If a teacher asks, *"Why did you separate X into this file?"* or *"How does Y work?"*, you will find the answers here.

---

## 1. Application Entry Points & Frontend

### `ui/app.py`
* **Why this?** You need a user-facing interface that isn't just a terminal. Streamlit is chosen because it allows rapid prototyping of Python-based data applications without writing complex React/JavaScript code.
* **What it does:** Renders the web-based chat interface. It captures user input, displays chat history, and makes HTTP requests to your backend API.
* **Connections:** It doesn't process data directly. Instead, it acts as a client calling `api/routes/knowledge.py` and `api/routes/multimodal.py`. Run via `streamlit run ui/app.py`.

### `api/main.py`
* **Why this?** This is the heart of the backend. By using FastAPI, you get high-performance, asynchronous endpoints with automatic Swagger documentation. Separating the backend (FastAPI) from the frontend (Streamlit) is a standard microservices pattern that allows both to scale independently.
* **What it does:** Initializes the FastAPI application, configures CORS (allowing the frontend to talk to the backend), and mounts the routers from `api/routes/`.
* **Connections:** Executed by `uvicorn` (the server). It imports and registers `ingestion.py`, `knowledge.py`, and `multimodal.py`.

### `api/schemas.py`
* **Why this?** When building an API, you must strictly define what data comes in and what goes out. This prevents malformed data from crashing your app.
* **What it does:** Uses Pydantic to define data models (like `QueryRequest`, `IngestionResponse`). FastAPI uses these to automatically validate incoming JSON payloads.
* **Connections:** Imported by all the route files in `api/routes/`.

---

## 2. API Routes (The Network Layer)

### `api/routes/ingestion.py`
* **Why this?** You need a dedicated endpoint to trigger the process of reading new documents into the system.
* **What it does:** Provides endpoints (like `POST /ingest`) to start processing documents. 
* **Connections:** When hit, it creates an instance of `IngestionPipeline` (from `src/chatbot/ingestion/pipeline.py`) and executes it.

### `api/routes/knowledge.py`
* **Why this?** This handles standard text-based question-answering. Separating it from ingestion keeps the API organized logically.
* **What it does:** Receives a user's question, asks the `ResponseGenerator` for an answer, and returns it.
* **Connections:** Calls the core generation logic in `src/chatbot/generation/generator.py`.

### `api/routes/multimodal.py`
* **Why this?** Handling queries with images requires different logic than pure text queries. A separate route keeps image-handling clean and isolated.
* **What it does:** Accepts both text and image uploads, routing them appropriately to the multimodal system.
* **Connections:** Calls `MultimodalRouter` in `src/chatbot/multimodal/router.py`.

---

## 3. Core Chatbot Systems (`src/chatbot/`)

### `config.py`
* **Why this?** Hardcoding things like database URLs, API keys, or folder paths is bad practice. Centralizing them makes the app easy to configure across different environments (dev, test, prod).
* **What it does:** Uses Pydantic `BaseSettings` to load environment variables from a `.env` file into structured Python objects.
* **Connections:** Imported literally everywhere in the app whenever a setting (like a file path or model name) is needed.

### `db/models.py` & `db/engine.py`
* **Why this?** To track what documents have been ingested and to remember past conversations, you need a relational database (SQL). SQLAlchemy is an ORM (Object-Relational Mapper) that lets you write Python classes instead of raw SQL queries.
* **What it does:** 
  * `models.py`: Defines the database tables (`Source`, `Document`, `Chunk`, `Message`) as Python classes.
  * `engine.py`: Manages the actual connection to the database (typically SQLite or PostgreSQL) and provides session handling.
* **Connections:** Used by the Ingestion Pipeline (to track documents) and Memory Manager (to track chats).

### `vectorstore/faiss_store.py`
* **Why this?** Standard SQL databases are terrible at similarity searches (e.g., "Find text that means the same thing as this question"). FAISS is a library optimized for finding similar high-dimensional vectors instantly.
* **What it does:** Wraps the FAISS index. It provides methods to `add()` new vectors or `search()` for existing ones.
* **Connections:** Called by the Ingestion Pipeline to save document embeddings, and by the Retriever to find relevant documents during a chat.

### `embeddings/encoder.py`
* **Why this?** AI models understand numbers, not text. You must convert text into a mathematical vector (an embedding) where similar sentences have similar vectors.
* **What it does:** Uses `sentence-transformers` to turn text chunks into dense vector embeddings.
* **Connections:** Called during ingestion (to embed documents) and during retrieval (to embed the user's question).

---

## 4. The Ingestion Pipeline (Data Processing)

### `ingestion/pipeline.py`
* **Why this?** Bringing a document into an AI system is a multi-step process (Read -> Clean -> Chunk -> Embed -> Save). The Pipeline design pattern orchestrates these steps cleanly.
* **What it does:** The boss of ingestion. It creates the source reader, runs the text through the cleaner and chunker, gets embeddings, and saves everything to SQL and FAISS.
* **Connections:** Uses `chunker.py`, `cleaner.py`, `faiss_store.py`, and `models.py`.

### `ingestion/chunker.py` & `ingestion/cleaner.py`
* **Why this?** LLMs have a context limit; they can't read a 1000-page book at once. You must break documents into smaller "chunks". The cleaner removes weird formatting or junk characters before chunking.
* **What it does:** Splits large text strings into smaller, overlapping segments (chunks).
* **Connections:** Used exclusively by the `pipeline.py`.

### `ingestion/sources/local_files.py`
* **Why this?** Abstracting the source of data means you could easily add a `S3BucketSource` or `WebScraperSource` later without rewriting the pipeline.
* **What it does:** Specifically reads `.txt`, `.pdf`, or other files from a local directory.

---

## 5. RAG (Retrieval-Augmented Generation) & LLMs

### `retrieval/retriever.py`
* **Why this?** When a user asks a question, the AI needs context to avoid hallucinating. The Retriever is responsible for finding that context.
* **What it does:** Takes the user's query, embeds it, asks `FaissStore` for similar vectors, and returns the corresponding text chunks.
* **Connections:** Called by the `ResponseGenerator` right before talking to the LLM.

### `generation/generator.py`
* **Why this?** This is the brain of the chatbot. It combines the user's prompt with the retrieved context so the LLM can give an informed answer.
* **What it does:** Manages the RAG workflow: gets the query -> calls Retriever -> formats the prompt -> calls the LLM -> returns the answer.
* **Connections:** Called by API routes. Depends heavily on `retriever.py` and the LLM client.

### `llm/base.py` & `llm/ollama.py`
* **Why this?** The `BaseLLMClient` is an interface (a contract). By using this, you aren't locked into Ollama. You could swap to OpenAI tomorrow by just creating an `OpenAIClient` that inherits from `base.py`, without rewriting the whole app.
* **What it does:** Sends the final prompt to the local Ollama server and streams back the generated text.
* **Connections:** Used by the `ResponseGenerator`.

---

## 6. Memory & Multimodal

### `memory/manager.py`
* **Why this?** Without memory, the AI treats every message as the first message. The manager maintains chat history.
* **What it does:** Saves user inputs and AI outputs to the SQL database. When a new query comes in, it fetches recent messages so the LLM has conversational context.
* **Connections:** Called by API routes to load/save messages for the current session.

### `multimodal/router.py` & `vision.py`
* **Why this?** If the user uploads an image, standard text RAG won't work. The router decides what kind of processing is needed.
* **What it does:** Analyzes the request. If there's an image, it passes it to `vision.py` to run it through a vision model (like LLaVA). If it's just text, it passes it to the standard `generator.py`.
* **Connections:** Called by `api/routes/multimodal.py`.

---

## Summary for your Defense
If asked about architecture, emphasize **Modularity and Separation of Concerns**:
1. **The UI (Streamlit)** is completely separate from the **Backend (FastAPI)**.
2. **Data Storage** is split into two optimal systems: **SQLAlchemy/SQLite** for metadata and history, and **FAISS** for fast similarity vector searches.
3. The RAG pipeline relies on abstractions (like `BaseLLMClient` or `BaseSource`) making the system highly extensible (easy to add new LLMs or data sources later).
