# INDmoney FactDesk

Citation-first, facts-only mutual fund FAQ assistant (MVP prototype).

FactDesk answers factual questions about a small, curated set of mutual fund schemes using official public sources (AMC, SEBI, AMFI). Every answer is designed to include:
- <= 3 sentences
- exactly 1 source link
- "Last updated from sources"

It refuses advice/performance/PII requests safely.

## Status

**Phase 0 (Project skeleton) implemented.**  
**Phase 1 (Ingestion/loading) implemented** — `src/ingest.py` fetches allow-listed sources, parses HTML/PDF, chunks content, writes `data/processed/chunks.jsonl`, and builds indexes (BM25 + optional local embeddings).  
**Phase 2 (Retrieval layer) implemented** — `src/scheme_resolver.py` resolves scheme aliases; `src/retriever.py` performs hybrid retrieval (BM25 + optional semantic), scheme/doc-type filtering, min-score fallback, and deterministic citation metadata.  
**Phase 3 (Embeddings) implemented** — `src/embeddings.py` builds/loads local sentence-transformer embeddings (`data/index/embeddings.npy`).  
**Phase 4 (UI & UX) implemented** — `app.py` Streamlit UI with welcome/examples/disclaimer, scheme filter, chat history, and answer/refusal/clarify/block/not-found/error cards (evidence peek, freshness badge, copy block). A baseline rule-based pipeline (`pii.py`, `router.py`, `generator.py`, `validator.py`, `pipeline.py`) powers the UI.

Current corpus is a small starter set of public AMFI/SEBI pages in `data/sources.csv`; AMC scheme-specific sources (15–25 total) still need to be confirmed and added (see `data/facts_check.md`).

## Project docs

- `PRD.md` - product requirements
- `architecture.md` - system architecture
- `Implementation.md` - phase-wise implementation plan
- `DEMO.md` - demo script/checklist
- `eval/sample_qa.md` - sample Q&A outputs

## Project structure

```text
INDMoneyChatbot/
  app.py                  # Streamlit UI (skeleton)
  requirements.txt
  .env.example
  config/
    settings.yaml
    schemes.yaml
    refusal_links.yaml
  data/
    sources.csv           # curated source registry (Phase 1)
    raw/                  # fetched source snapshots
    processed/            # chunks.jsonl
    index/                # vector + BM25 indexes
  prompts/
    router.txt
    answer.txt
    refusal.txt
  src/
    ingest.py
    pii.py
    router.py
    scheme_resolver.py
    retriever.py
    generator.py
    validator.py
    pipeline.py
    models.py
  eval/
    golden_set.csv
    run_eval.py
    sample_qa.md
  tests/
```

## Setup

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

Add your LLM key to `.env` when implementing Phase 3.

## Run (Streamlit UI - local)

```bash
streamlit run streamlit_app.py
```

## Run (API + Web Chat UI)

```bash
uvicorn server.main:app --reload
# Open http://127.0.0.1:8000/  (chat UI)
# POST http://127.0.0.1:8000/ask  {"question":"What is exit load?"}
# GET  http://127.0.0.1:8000/health
```

## Deploy (Vercel)

This repo includes a Vercel FastAPI entrypoint (`app.py`) and `vercel.json`.

- **Framework preset:** Other
- **Build command:** *(none)*
- **Output directory:** *(none)*
- **Install command:** default (`pip install -r requirements.txt`)
- **Startup command:** *(none; serverless)*
- **Env vars:** none required for the current extractive baseline (optional later: `GROQ_API_KEY`)

Notes:
- Top-level `app.py` exports `server.main:app` (required by Vercel FastAPI detection).
- `requirements.txt` is slim for serverless. Use `pip install -r requirements-dev.txt` for local/dev.
- Streamlit local demo: `streamlit_app.py`. CLI prototype: `cli.py`.
- On Vercel, query-time embedding model loading is unavailable; retrieval falls back to BM25/lexical over bundled `data/processed/chunks.jsonl`.

## Next phases

- **Phase 1:** curate `data/sources.csv` and build ingestion/index
- **Phase 2:** hybrid retrieval + scheme resolver
- **Phase 3:** PII shield, router, grounded generator, validator, pipeline
- **Phase 4:** full answer/refusal/clarify/block UI cards
- **Phase 5:** golden-set evaluation and tuning
- **Phase 6:** README/sample Q&A/demo packaging

## Disclaimer

Facts-only. No investment advice. Answers are drawn from official AMC, SEBI and AMFI documents and may not reflect the latest updates. Mutual fund investments are subject to market risks; please read all scheme-related documents carefully.

