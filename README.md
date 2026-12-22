# PolicyPilot — Enterprise RAG Document Q&A Assistant

PolicyPilot is a production-style Retrieval-Augmented Generation (RAG) chatbot for searching enterprise policies, contracts, and manuals with **Role-Based Access Control (RBAC)**, **hybrid search**, **reranking**, **AI safety guardrails**, and a built-in **web chat UI**.

## Architecture

```text
User Query (Chat UI / REST API)
  ↓
Input Guardrails (Prompt-Injection Blocking + Presidio PII Masking)
  ↓
RBAC Role Filter (only searches documents the user's role can access)
  ↓
Hybrid Search (BM25 Keyword + Sentence-Transformer Vector + RRF Fusion)
  ↓
Cross-Encoder Reranker (selects Top 5 most relevant chunks)
  ↓
Grounded Answer + Page-Level Citations
  ↓
Output Guardrail (PII Redaction) → Response
```

## Key Features
- **Interactive Chat UI (`src/app.py`):** Built-in web interface served at `/` with message bubbles, a live **Role** selector (`hr_admin`, `executive`, `legal`, `employee`), quick-test chips, latency badges, PII-masking indicators, and expandable source citations.
- **Document Ingestion (`src/ingest.py`):** Parses PDFs into overlapping chunks while preserving `doc_id`, `page` number, and `allowed_roles` metadata (464 chunks generated from sample HR policies).
- **RBAC-Filtered Hybrid Search (`src/retrieve.py`):** Combines `rank-bm25` exact keyword matching with `all-MiniLM-L6-v2` semantic vector search via Reciprocal Rank Fusion (RRF), then reranks candidates with `cross-encoder/ms-marco-MiniLM-L-6-v2`.
- **Safety Guardrails (`src/guardrails.py`):** Uses Microsoft Presidio to automatically mask emails, phone numbers, credit cards, and SSNs on both input and output, and blocks prompt-injection attempts before retrieval.
- **REST API (`src/app.py`):** Exposes a `/chat` endpoint via FastAPI with interactive Swagger documentation at `/docs`.
- **Evaluation Suite (`eval/run_ragas.py`):** Benchmarks retrieval quality against `eval/golden_dataset.json`.

## Project Structure

```text
PolicyPilot/
├── data/                    # Sample policy PDFs and generated chunks.json
├── eval/
│   ├── golden_dataset.json  # Test questions, roles, and expected documents
│   └── run_ragas.py         # Retrieval evaluation script (Hit Rate@5, MRR)
├── src/
│   ├── app.py               # FastAPI server + built-in Chat UI
│   ├── guardrails.py        # PII masking & prompt-injection checks
│   ├── ingest.py            # PDF parsing, chunking, and RBAC tagging
│   └── retrieve.py          # Hybrid search, RRF, RBAC filter, and reranker
├── .env.example             # Environment variable template
├── .gitignore
├── README.md
└── requirements.txt
```

## Evaluation Results
Run on the sample HR policy dataset (`eval/golden_dataset.json`):

| Metric | Score |
| :--- | :--- |
| **Hit Rate @ 5** | **100.00% (3/3)** |
| **MRR (Mean Reciprocal Rank)** | **1.000** |

## Quickstart

```bash
# 1. Activate virtual environment (Windows)
venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Ingest PDFs from data/
python src/ingest.py

# 4. Run the chatbot server
uvicorn src.app:app --reload
```

- **Chat UI:** Open `http://127.0.0.1:8000` in your browser.
- **API Docs (Swagger):** Open `http://127.0.0.1:8000/docs`.

### Run Evaluation
```bash
python -m eval.run_ragas
```

## Next Steps / Extensions
- Connect Azure OpenAI or OpenAI via `.env` inside `generate_answer()` in `src/app.py`.
- Replace local `data/chunks.json` storage with Azure AI Search or PostgreSQL (`pgvector`).
- Expand `eval/golden_dataset.json` to 30–50 questions covering negative/unanswerable and cross-role RBAC cases.
