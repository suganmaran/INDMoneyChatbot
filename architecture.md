# Architecture: INDmoney FactDesk

> Derived from `PRD.md` (v1.0 MVP).  
> **Product:** FactDesk — a citation-first, facts-only mutual fund FAQ assistant for INDmoney.  
> **Core principle:** *Trust is the feature.* Answers are grounded in official sources, carry exactly one citation, and refuse advice/performance requests safely.

---

## 1. Architecture Goals

- **Grounded answers only:** respond strictly from a curated corpus (AMC/SEBI/AMFI).
- **Verifiable provenance:** every answer includes exactly one source link + "Last updated from sources".
- **Safe by default:** block PII, refuse advice/performance/suitability questions, and avoid return claims.
- **Small-corpus precision:** optimize for correctness over breadth (15–25 URLs, 3–5 schemes).
- **Simple, hostable MVP:** single-service Python app with local/persistent index.

## 2. High-Level System Context

```text
+-------------------+         +-----------------------------+
|   End User (Web)  |  <--->  |   FactDesk UI (Streamlit)   |
|  investor/support |         |  - welcome/examples         |
+-------------------+         |  - chat + answer cards      |
                              |  - scheme chips / copy      |
                              +-------------+---------------+
                                            |
                                            v
                              +-----------------------------+
                              |     Query Pipeline (API)    |
                              |  PII shield -> Router ->    |
                              |  Retrieve -> Generate ->    |
                              |  Validate -> Render         |
                              +-------------+---------------+
                                            |
                  +-------------------------+--------------------------+
                  |                                                    |
                  v                                                    v
     +-------------------------+                        +---------------------------+
     |  Local Index / Metadata |                        |   LLM API (chat model)    |
     |  - Chroma/FAISS vectors |                        |  - intent classification  |
     |  - BM25 index           |                        |  - grounded answer draft  |
     |  - chunks.jsonl         |                        |  (temp 0-0.2)             |
     |  - sources.csv          |                        +---------------------------+
     +------------+------------+
                  ^
                  | ingestion (offline / scheduled)
     +------------+------------+
     |  Official Public Sources |
     |  AMC, AMFI, SEBI pages   |
     |  (HTML / PDF)            |
     +--------------------------+
```

## 3. Component Architecture

### 3.1 Frontend (UI) — `app.py` (Streamlit)

**Responsibilities**
- Render welcome screen, 3 example questions, and persistent disclaimer: "Facts-only. No investment advice."
- Capture user query (max 300 chars) and optional scheme filter/chips.
- Display response cards (Answer / Refusal / Clarify / Block / Not found / Error).
- Show source chip (single link), "Last updated from sources", freshness badge, evidence peek, and copy button.
- Keep state in session only (no long-term user memory).

**UI states:** Empty, Loading, Answer, Refusal, Clarify, Block (PII), Not found, Error.

### 3.2 Orchestrator — `src/pipeline.py`

Central coordinator for a single query. Enforces the end-to-end order:

```text
answer_query(text)
  -> PII shield
  -> Intent router
  -> (refusal?) refusal composer
  -> (answerable?) scheme resolver
  -> retriever (hybrid search)
  -> grounded generator
  -> validator (retry once if needed)
  -> answer card payload
```

### 3.3 PII Shield — `src/pii.py`

**Runs first**, before logging/routing/LLM.
- Detects PAN, Aadhaar, Indian phone numbers, emails, account/folio-like numbers, OTP patterns.
- On match: return a **block** response and discard the raw text (no storage, no logs of content).
- User message: "Please don't share personal or account details. I only need your question about the scheme."

### 3.4 Intent Router (Fact-vs-Advice Gate) — `src/router.py`

Classifies each query into one intent:

| Intent | Action |
| --- | --- |
| `FACT_LOOKUP` | Retrieve & answer with citation |
| `PROCESS_HOWTO` | Retrieve steps & answer with citation |
| `GLOSSARY` | Retrieve definition & answer with citation |
| `ADVICE_REFUSE` | Refuse + educational link |
| `PERFORMANCE_REFUSE` | Refuse + official factsheet link (no figures) |
| `PII_BLOCK` | Block (handled by shield) |
| `OUT_OF_SCOPE` | Polite decline + scope reminder/link |

**Design:**
- **Step 1 (rules):** regex/keyword triggers for advice/performance/scope.
- **Step 2 (LLM):** JSON classification for ambiguous cases (`intent, field, scheme, confidence`).
- **Conflict policy:** if rules say refuse and LLM says fact -> **refuse**. When in doubt, refuse.

### 3.5 Scheme Resolver — `src/scheme_resolver.py`

- Detects which of the configured schemes (from `config/schemes.yaml`) the query refers to (name/alias matching).
- If the field requires a scheme and none is found, return a **clarify** response with tappable scheme chips (no guessing).

### 3.6 Retriever (Hybrid RAG) — `src/retriever.py`

**Inputs:** query, resolved scheme, intent field.  
**Corpus:** only allow-listed, pre-ingested AMC/SEBI/AMFI chunks.

**Retrieval strategy:**
- **Pre-filter:** `scheme == resolved_scheme OR scheme == GENERAL`; prefer doc types by field (factsheet/KIM/SID/scheme_page/edu).
- **Hybrid ranking:** `0.6 * semantic + 0.4 * BM25` (normalized).
- **Top-k:** retrieve 5, pass top 3 to generator.
- **Threshold:** below min score -> "not found" fallback with closest official page.
- **Citation source:** URL/metadata comes from the best supporting chunk (not from the LLM).

### 3.7 Grounded Answer Generator — `src/generator.py`

- Builds prompts from `prompts/` (router/answer/refusal).
- Generates answers using **only retrieved passages** (temp 0–0.2).
- Output contract: <=3 sentences, plain language, no opinions/recommendations, no computed/compared returns, no URLs in text (system attaches citation).
- Returns JSON with `answer` and `evidence` (exact short phrase from passage for "Show me the line").
- Refusals use deterministic templates; LLM only selects the topic-matched educational link.

### 3.8 Validator / Guardrails — `src/validator.py`

Post-generation checks (fail -> retry once with stricter prompt -> safe fallback):

- **V1** <= 3 sentences
- **V2** exactly 1 link (from chunk metadata)
- **V3** link domain in allow-list
- **V4** number grounding (every number/percentage appears in passages)
- **V5** no advice language ("should", "recommend", "best", "safe for you", etc.)
- **V6** no performance/return figures (except pointing to factsheet when appropriate)
- **V7** no PII echoed
- **V8** freshness metadata present (flag stale by doc type)
- **V9** evidence snippet exists verbatim in passage and is < 15 words

### 3.9 Ingestion Pipeline — `src/ingest.py` (offline)

Builds the trusted corpus and index.

```text
sources.csv -> fetch -> parse -> normalize -> chunk -> embed/index -> persist
```

**Steps**
1. Read `sources.csv`; reject non-allow-listed domains.
2. Fetch & snapshot raw HTML/PDF into `data/raw/`; record `fetched_on` and checksum.
3. Parse HTML (strip nav/footer/scripts; keep headings/lists/tables) and PDF (per-page text; flag broken tables).
4. Extract `doc_date` (e.g., factsheet "as on" date), fallback to `fetched_on`.
5. Section-aware chunking (200–350 tokens, 40 overlap) with metadata prefix `[Scheme | DocType | Section]`.
6. Embed + index into Chroma/FAISS and build BM25 index; persist to `data/index/`.
7. Emit ingestion report; flag sources with <3 chunks.
8. Manual spot-check critical fields per scheme (log in `data/facts_check.md`).

## 4. Data Architecture

### 4.1 Source of Truth

- **`data/sources.csv`** — curated allow-listed URL registry (deliverable).  
  Columns: `id, url, publisher, doc_type, scheme, title, fetched_on, doc_date, checksum`.
- **`data/raw/`** — fetched snapshots (HTML/PDF) for traceability.
- **`data/processed/chunks.jsonl`** — chunked, metadata-rich text used for retrieval.
- **`data/index/`** — persisted vector index + BM25 artifacts.

### 4.2 Chunk Metadata (key to citation & filtering)

```json
{
  "chunk_id": "S03_007",
  "source_id": "S03",
  "url": "<canonical source url>",
  "doc_type": "kim",
  "scheme": "<scheme name>",
  "section": "Load Structure",
  "page": 12,
  "doc_date": "2026-11-30",
  "fetched_on": "2026-12-05",
  "text": "..."
}
```

This metadata enables: scheme/doc-type filtering, deterministic citation, freshness badge, and evidence peek.

### 4.3 Runtime Data / State

- **Session state only:** in-memory chat/UI state per user session (Streamlit session state).
- **No persistence of user queries/content** beyond current session (and no PII logging).
- **Logs (allowed):** anonymised operational metrics only (intent class, scheme, latency, outcome flags) — never raw query when PII risk exists.

## 5. Key Runtime Flows

### 5.1 Factual answer flow (happy path)

```text
User asks: "What is the exit load for Scheme X?"
  -> PII shield: clean
  -> Router: FACT_LOOKUP (field=exit_load, scheme=X)
  -> Retriever: filter scheme=X/GENERAL, prefer KIM/SID/scheme_page; top chunks
  -> Generator: <=3 sentence answer + evidence (from passages only)
  -> Validator: 1 link, domain ok, numbers grounded, no advice
  -> UI: answer card + source chip + last updated + freshness + copy
```

### 5.2 Advice/performance refusal flow

```text
User asks: "Should I invest in this ELSS?" / "Which gave better returns?"
  -> PII shield: clean
  -> Router: ADVICE_REFUSE or PERFORMANCE_REFUSE
  -> Refusal composer: deterministic template + topic-matched educational/factsheet link
  -> UI: refusal card (same layout, neutral accent)
```

### 5.3 PII block flow

```text
User pastes PAN/phone/email/account number
  -> PII shield: MATCH
  -> Drop input (no log/store/LLM)
  -> UI: inline warning block message
```

### 5.4 Ambiguous scheme flow

```text
User asks: "What is the expense ratio?"
  -> Router: FACT_LOOKUP (scheme missing)
  -> Scheme resolver: ambiguous
  -> UI: clarify card + scheme chips (no guessing)
```

### 5.5 Not-found / low-confidence flow

```text
Retriever returns no/low-score support OR validator fails twice
  -> Return: "I couldn't find this in the official documents I have."
  -> Link: closest official page (allow-listed)
```

## 6. Configuration & Prompt Architecture

- **`config/settings.yaml`:** allow-listed domains, retrieval weights/k/threshold, LLM params (temp/max tokens), freshness windows, limits, logging policy.
- **`config/schemes.yaml`:** scheme names/aliases/categories used by resolver and filters.
- **`config/refusal_links.yaml`:** topic -> verified educational link map.
- **`prompts/`:** `router.txt`, `answer.txt`, `refusal.txt` (versioned, testable).

This separates policy/content from code and supports safe tuning.

## 7. Security, Privacy, and Compliance Controls

- **Allow-list only:** AMC/SEBI/AMFI domains; reject others at ingestion and validation.
- **PII minimization:** detect-and-drop before processing; no raw PII storage/logging.
- **No advice/performance claims:** router + validator + prompt constraints + template refusals.
- **Grounding & hallucination control:** corpus-only retrieval, number-grounding check, single-link enforcer, safe fallback.
- **Transparency:** citation + last-updated date + persistent disclaimer; market-risk footer text.
- **Statelessness:** no user profiles, no long-term chat memory.
- **Secrets:** API keys in `.env` (never committed).

## 8. Observability & Evaluation

- **Runtime metrics (anonymised):** intent class, scheme, latency, retrieval score, validator pass/fail, refusal/block/not-found counts.
- **Quality evaluation:** golden set (`eval/golden_set.csv`) + `run_eval.py` for accuracy, citation correctness, refusal recall, false-refusal rate, latency.
- **Regression:** re-run golden set on every re-ingestion/prompt change.

## 9. Deployment View (MVP)

```text
[Developer/CI]
   |  python src/ingest.py  (builds data/index + processed chunks)
   v
[App Host: Streamlit Community Cloud / HF Space / local]
   |  streamlit run app.py
   |  reads: config/, prompts/, data/index/, data/processed/, data/sources.csv
   |  calls: LLM API (HTTPS) using env var key
   v
[End users via browser]
```

- Single deployable app + prebuilt local index for the MVP.
- Optional stretch: scheduled source-change watcher (checksum compare) that flags re-verification before updating "last updated" dates.

## 10. Key Architecture Decisions (ADRs summary)

1. **RAG over fine-tuning:** small, changing, auditable corpus; citations required.
2. **Hybrid retrieval (BM25 + embeddings):** handles exact finance terms and semantic phrasing.
3. **Metadata-first citation:** links come from chunk metadata, never LLM-generated URLs.
4. **Router before retrieval:** makes answer-vs-refuse explicit and testable; blocks unsafe intents early.
5. **Deterministic guardrails:** validator enforces length/link/domain/number-grounding/advice/PII rules.
6. **Stateless, no-PII design:** minimizes compliance risk.
7. **Local index (Chroma/FAISS):** zero-infra MVP, easy hosting.

## 11. Future Evolution (post-MVP)

- Multi-AMC/scheme scaling with namespace-per-AMC indexes and stronger metadata filters.
- Side-by-side facts-only comparison cards (no returns).
- Scheduled re-ingestion + source-change alerts and re-verification queue.
- Hindi/regional language support and voice input.
- Embeddable widget for INDmoney help centre + analytics dashboard for common queries.
- Optional service split: `ui` + `query-api` + `ingestion worker` if scale/ops require.
