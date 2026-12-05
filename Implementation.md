# Implementation Plan: INDmoney FactDesk

> Based on `architecture.md` and `PRD.md` (v1.0 MVP).  
> Goal: build a citation-first, facts-only mutual fund FAQ assistant with phase-wise delivery, clear acceptance criteria, and safe rollout.

---

## 0. Implementation Principles

- **Trust over breadth:** ship a small, correct corpus (15–25 URLs, 3–5 schemes) before expanding.
- **Guardrails before polish:** PII blocking, refusal logic, and citation/number validation are P0.
- **Metadata is the source of truth:** citations, dates, and freshness come from chunk/source metadata, not the LLM.
- **Thin vertical slices:** each phase should produce a testable artifact.
- **No PII persistence:** never log or store raw user input that may contain PII.

## 1. Phase Overview

| Phase | Name | Primary outcome | Depends on |
| --- | --- | --- | --- |
| 0 | Project setup & foundations | Runnable repo skeleton, config, schemas | — |
| 1 | Corpus curation & ingestion | Curated sources + parsed/chunked/indexed corpus | Phase 0 |
| 2 | Retrieval layer | Hybrid search with scheme/doc-type filtering and citations | Phase 1 |
| 3 | Safety & answer pipeline | PII shield, router, generator, validator, orchestration | Phase 2 |
| 4 | UI & user experience | Streamlit app with answer/refusal/clarify/block cards | Phase 3 |
| 5 | Evaluation & hardening | Golden-set eval, tuning, edge-case fixes | Phase 4 |
| 6 | Packaging & demo | README, sample Q&A, deploy/demo video, handoff | Phase 5 |

**Suggested timeline (from PRD):** 7 days (can be stretched; phases remain the same).

---

## 2. Prerequisites

### 2.1 Decisions to lock before coding
- [ ] Select **1 AMC** (SEBI-registered, available on INDmoney) and **3–5 schemes** (large-cap, flexi-cap/index, ELSS; optional hybrid/debt).
- [ ] Confirm official source URLs (AMC/AMFI/SEBI only) and verify they open.
- [ ] Confirm LLM provider/model to use (chat model, low temperature) and API key availability.
- [ ] Confirm hosting target (Streamlit Community Cloud / Hugging Face Space / local + demo video).

### 2.2 Local environment
- Python 3.11+
- Git (optional but recommended)
- Virtual environment (`venv`)
- `.env` for API keys (never commit)

---

## 3. Detailed Phases

## Phase 0 — Project Setup & Foundations

**Objective:** Create a clean, runnable project skeleton with config and data contracts.

### Tasks
1. **Create repo structure**
   - Create folders/files as per architecture:
     - `app.py`
     - `src/` (`ingest.py`, `pii.py`, `router.py`, `scheme_resolver.py`, `retriever.py`, `generator.py`, `validator.py`, `pipeline.py`, `models.py`)
     - `config/` (`settings.yaml`, `schemes.yaml`, `refusal_links.yaml`)
     - `prompts/` (`router.txt`, `answer.txt`, `refusal.txt`)
     - `data/` (`raw/`, `processed/`, `index/`)
     - `eval/` (`golden_set.csv`, `run_eval.py`, `sample_qa.md`)
     - `tests/` (`test_pii.py`, `test_router.py`, `test_validator.py`)
2. **Add project metadata files**
   - `README.md` (skeleton)
   - `requirements.txt`
   - `.env.example` (e.g., `LLM_API_KEY=`)
   - `.gitignore` (include `.env`, `data/raw/` optional policy, `__pycache__/`, `.venv/`)
3. **Define configuration**
   - `config/settings.yaml`: allowed domains, retrieval params (`k`, weights, threshold), LLM params, freshness windows, limits, logging policy.
   - `config/schemes.yaml`: selected schemes with canonical names, aliases, category.
   - `config/refusal_links.yaml`: topic -> verified AMFI/SEBI/AMC/factsheet URLs.
4. **Define data contracts**
   - Implement dataclasses/models in `src/models.py` (`RouterResult`, `Answer`, chunk/source metadata models).
   - Define `sources.csv` schema (header) in `data/sources.csv`.
5. **Add basic app bootstrap**
   - Minimal `app.py` that loads config and renders a placeholder page.
   - Simple logging utility (no raw query logging).

### Deliverables
- Repo skeleton matching architecture
- Config files with initial values
- `models.py` contracts
- Empty/initialized `sources.csv`

### Acceptance criteria
- [ ] `pip install -r requirements.txt` succeeds
- [ ] `streamlit run app.py` launches placeholder UI
- [ ] Configs load without errors
- [ ] No secrets committed

---

## Phase 1 — Corpus Curation & Ingestion

**Objective:** Build a trusted, indexed corpus from official sources with traceable metadata.

### Tasks
1. **Curate source list (`data/sources.csv`)**
   - Collect 15–25 public canonical URLs (AMC/SEBI/AMFI only).
   - Fill columns: `id, url, publisher, doc_type, scheme, title, fetched_on, doc_date, checksum`.
   - Validate domain allow-list manually.
2. **Implement ingestion (`src/ingest.py`)**
   - Read `sources.csv`; skip/reject non-allow-listed domains.
   - Fetch pages/PDFs and save snapshots to `data/raw/`.
   - Parse content:
     - HTML: strip nav/footer/scripts; preserve headings/lists/tables.
     - PDF: page-wise extraction; flag broken table pages.
   - Extract `doc_date` (regex like "as on ...") with fallback to `fetched_on`.
   - Compute checksum of cleaned text.
3. **Chunking**
   - Section-aware chunking (200–350 tokens, 40 overlap).
   - Prefix chunks with `[Scheme | DocType | Section]` for embedding context.
   - Write `data/processed/chunks.jsonl` with full metadata (`chunk_id`, `source_id`, `url`, `doc_type`, `scheme`, `section`, `page`, `doc_date`, `fetched_on`, `text`).
4. **Index build**
   - Create embeddings and persist vector index (Chroma/FAISS) to `data/index/`.
   - Build BM25 index and persist (pickle) to `data/index/`.
   - Emit ingestion report (chunks per source; warn if < 3 chunks).
5. **Manual fact spot-check (required)**
   - For each scheme, verify extracted values for: expense ratio, exit load, minimum SIP, benchmark, riskometer.
   - Record results in `data/facts_check.md`.

### Deliverables
- Completed `data/sources.csv` (15–25 URLs)
- `data/raw/` snapshots
- `data/processed/chunks.jsonl`
- `data/index/` (vector + BM25)
- `data/facts_check.md`
- Ingestion report output

### Acceptance criteria
- [ ] All sources are allow-listed (AMC/SEBI/AMFI)
- [ ] Ingestion runs end-to-end without manual patching
- [ ] Every chunk has URL + scheme + doc_type + date metadata
- [ ] Critical fields spot-checked against source documents
- [ ] No broken/empty-source ingestion goes unnoticed (warnings logged)

### Risks / notes
- PDF table parsing may be noisy; prefer HTML scheme pages for numeric fields when available.
- Factsheet "as on" dates must be captured for freshness badge.

---

## Phase 2 — Retrieval Layer

**Objective:** Retrieve the most relevant, scheme-correct passages and provide deterministic citation metadata.

### Tasks
1. **Implement `src/scheme_resolver.py`**
   - Match scheme names/aliases from `schemes.yaml`.
   - Return resolved scheme or `None`.
2. **Implement `src/retriever.py`**
   - Load vector index + BM25 index from `data/index/`.
   - Pre-filter by scheme (`resolved` OR `GENERAL`) and preferred doc types by field.
   - Hybrid scoring: `0.6 * semantic + 0.4 * BM25` (normalized).
   - Return top 5, select top 3 for generation.
   - Apply min-score threshold; return "not found" signal when low confidence.
3. **Field-to-doc routing**
   - Encode preferred doc types (expense ratio -> factsheet/scheme_page, exit load -> kim/sid/scheme_page, etc.).
4. **Citation selection**
   - Choose citation from the highest-scoring supporting chunk.
   - Ensure citation payload includes `source_url`, `source_label`, `last_updated`, `evidence` candidate.
5. **Local smoke tests**
   - CLI/script to query retriever and print top chunks + metadata.

### Deliverables
- Working `scheme_resolver.py`
- Working `retriever.py` with hybrid search
- Retrieval smoke-test script/command

### Acceptance criteria
- [ ] Queries return scheme-relevant chunks (no cross-scheme leakage in common cases)
- [ ] Each retrieved result includes full metadata (URL, doc type, scheme, date, section)
- [ ] Low-score queries trigger not-found fallback signal
- [ ] Citation is deterministic (metadata-based)

---

## Phase 3 — Safety & Answer Pipeline

**Objective:** Implement the full guarded query pipeline (PII -> router -> retrieval -> grounded generation -> validation).

### Tasks
1. **PII shield (`src/pii.py`)**
   - Implement regex detectors: PAN, Aadhaar, phone, email, account/folio-like numbers, OTP patterns.
   - Run before routing/logging/LLM.
   - Return block response; ensure raw text is not logged/stored.
2. **Intent router (`src/router.py`)**
   - Rule-based triggers for advice/performance/scope.
   - LLM classifier for ambiguous cases using `prompts/router.txt`.
   - Enforce conflict policy (rules refuse wins over LLM fact).
   - Return `RouterResult` JSON/obj.
3. **Prompt pack (`prompts/`)**
   - Finalize `router.txt`, `answer.txt`, `refusal.txt`.
   - Include contrast examples in router prompt.
4. **Generator (`src/generator.py`)**
   - Grounded answer generation from retrieved passages only.
   - Refusal composer using deterministic templates + topic-matched link from `refusal_links.yaml`.
   - "Not found" response composer with closest official page.
5. **Validator (`src/validator.py`)**
   - Implement V1–V9 checks (sentence count, single link, allow-list domain, number grounding, advice/perf language, PII echo, freshness, evidence).
   - Retry once with stricter instruction on failure; then safe fallback.
6. **Pipeline orchestration (`src/pipeline.py`)**
   - Wire end-to-end flow per architecture.
   - Support response kinds: `answer`, `refusal`, `clarify`, `block`, `not_found`, `error`.
7. **Unit tests**
   - `tests/test_pii.py`: 5+ positive/negative cases per pattern (include false-positive guards like years/scheme codes).
   - `tests/test_router.py`: fact vs advice/performance contrast cases.
   - `tests/test_validator.py`: sentence count, multi-link/zero-link, number grounding, advice language, domain allow-list.

### Deliverables
- `pii.py`, `router.py`, `generator.py`, `validator.py`, `pipeline.py`
- Final prompt files
- Passing unit tests for guardrails

### Acceptance criteria
- [ ] PII inputs are blocked before LLM/retrieval and not logged
- [ ] Advice/performance queries are refused with appropriate educational/factsheet link
- [ ] Factual answers are <=3 sentences with exactly 1 allow-listed citation
- [ ] Numbers in answers are grounded in retrieved passages
- [ ] Validator retry/fallback works (no unsafe output on failure)

---

## Phase 4 — UI & User Experience

**Objective:** Deliver the Streamlit UI with the signature answer card and safe interaction states.

### Tasks
1. **Build layout (`app.py`)**
   - Header/welcome line.
   - 3 tappable example questions.
   - Persistent disclaimer: "Facts-only. No investment advice."
   - Scheme filter/chips (All + configured schemes).
   - Chat area + input box.
2. **Render response cards**
   - Answer card: answer text, source chip, last-updated line.
   - Refusal card: same layout, neutral accent, educational link.
   - Clarify card: short question + scheme chips.
   - Block card: inline warning (PII).
   - Not-found card: honest fallback + closest official page.
   - Error card: friendly retry (no stack traces).
3. **Add differentiating UI features (P1)**
   - Evidence peek ("Show me the line") collapsible.
   - Freshness badge (Fresh / Check source / Static) based on doc type/date.
   - Copy answer button (answer + source + last updated).
4. **Session/state handling**
   - Store chat history in session state only.
   - Clear/ignore blocked PII input.
   - Disable/handle empty submits; enforce max query length (300 chars).
5. **Accessibility & UX polish**
   - Keyboard submit, readable contrast, labels for buttons/links.
   - Links open in new tab (`rel="noopener"` where applicable).
   - Expandable footer with full disclaimer snippet.

### Deliverables
- Fully functional `app.py`
- UI states implemented
- Evidence/freshness/copy features (P1)

### Acceptance criteria
- [ ] Welcome screen shows required line, 3 examples, and disclaimer
- [ ] All response kinds render correctly
- [ ] Every answer/refusal card shows exactly one source link
- [ ] No PII is displayed back or persisted
- [ ] App works on mobile-width layout (basic responsiveness)

---

## Phase 5 — Evaluation & Hardening

**Objective:** Prove quality against PRD metrics and fix failure modes before submission.

### Tasks
1. **Build golden set (`eval/golden_set.csv`)**
   - 60–80 queries: factual, process, glossary, advice/performance traps, PII probes, out-of-scope, injections.
   - Include expected intent, scheme, field, source, must_refuse, notes.
2. **Implement evaluation runner (`eval/run_eval.py`)**
   - Run pipeline on golden set.
   - Report pass/fail by category, accuracy, refusal recall, false-refusal rate, citation correctness flag, latency.
3. **Adversarial testing**
   - Paraphrased advice, mixed intent, typos/Hinglish, prompt injection attempts.
   - Verify router/validator rules hold.
4. **Tune**
   - Adjust retrieval threshold/weights/top-k.
   - Improve router rules/prompt contrast pairs.
   - Tighten validator patterns (advice/perf/number grounding) to reduce false passes/fails.
5. **Performance check**
   - Measure median response time; optimize obvious bottlenecks (caching index load, trimming prompt context).

### Deliverables
- `eval/golden_set.csv`
- `eval/run_eval.py` results
- Tuning changes documented (changelog in README or notes)

### Acceptance criteria (MVP targets)
- [ ] Factual accuracy on golden set >= 95%
- [ ] Citation correctness >= 98% (manual audit sample)
- [ ] Exactly one link per answer = 100%
- [ ] Answer length <= 3 sentences = 100%
- [ ] Advice/performance refusal recall >= 98%
- [ ] False refusal rate on legitimate factual questions <= 5%
- [ ] PII block rate on seeded inputs = 100%
- [ ] Median response time < 3 seconds (target)

---

## Phase 6 — Packaging, Demo & Handoff

**Objective:** Prepare the submission/demo package and make the project reproducible.

### Tasks
1. **Documentation**
   - Finalize `README.md` (what it is, scope, setup, run, architecture, eval results, limits, disclaimer).
   - Add `eval/sample_qa.md` (5–10 Q&As with query, answer, source link, last-updated line).
   - Ensure disclaimer snippet is present in UI and docs.
2. **Repo hygiene**
   - Verify `.env` not committed; `.env.example` present.
   - Pin/clean `requirements.txt`.
   - Confirm `sources.csv` is complete and URLs are valid.
3. **Deployment/demo**
   - Deploy to Streamlit Community Cloud or Hugging Face Space (preferred), OR record <=3-minute demo video.
   - Follow demo script from PRD (welcome -> factual answers -> process -> refusals -> PII block + clarify -> sources/eval/limits).
4. **Final acceptance pass**
   - Run through Definition of Done checklist.

### Deliverables
- Final `README.md`
- `eval/sample_qa.md`
- Working prototype link or <=3-min demo video
- Submission-ready repo

### Acceptance criteria
- [ ] A new developer can set up and run using README
- [ ] Sample Q&A file contains 5–10 real queries with links
- [ ] Demo shows facts, refusal, PII block, and citation behavior
- [ ] All DoD items in PRD section 38 are satisfied or explicitly noted

---

## 4. Cross-Cutting Workstreams (run throughout)

### 4.1 Security & compliance
- Maintain domain allow-list enforcement in ingestion and validator.
- Keep PII shield as first step in pipeline.
- Review prompts/validator for advice/performance leakage.

### 4.2 Data quality
- Re-run ingestion report after source changes.
- Update checksums and `fetched_on`/`doc_date`.
- Spot-check numeric fields after any parser change.

### 4.3 Testing
- Unit tests for PII/router/validator on every change.
- Golden-set regression before demo/release.

### 4.4 Observability
- Log only anonymised metrics: intent, scheme, latency, outcome flags, validator failures.
- Never log raw user text for PII-blocked cases.

---

## 5. Suggested File-by-File Build Order

1. `config/settings.yaml`, `config/schemes.yaml`, `config/refusal_links.yaml`
2. `data/sources.csv` (schema + initial URLs)
3. `src/models.py`
4. `src/ingest.py` (+ parsing/chunk/index helpers)
5. `src/scheme_resolver.py`
6. `src/retriever.py`
7. `src/pii.py`
8. `prompts/router.txt`, `prompts/answer.txt`, `prompts/refusal.txt`
9. `src/router.py`
10. `src/generator.py`
11. `src/validator.py`
12. `src/pipeline.py`
13. `app.py`
14. `tests/*`
15. `eval/golden_set.csv`, `eval/run_eval.py`, `eval/sample_qa.md`
16. `README.md`

---

## 6. Definition of Done (Implementation)

- [ ] Corpus: 15–25 allow-listed AMC/SEBI/AMFI URLs in `sources.csv`
- [ ] Index built and traceable to source metadata
- [ ] Pipeline enforces: PII block -> intent gate -> grounded retrieval -> validated answer
- [ ] Answers: <=3 sentences, exactly 1 citation, last-updated date shown
- [ ] Refusals: advice/performance blocked with educational/factsheet link
- [ ] UI: welcome + 3 examples + persistent disclaimer + card states
- [ ] Eval targets met (or gaps documented with mitigation)
- [ ] README + sample Q&A + demo/link ready

## 7. Post-MVP Backlog (next phases)

- **Phase 7:** Multi-AMC/scheme expansion + side-by-side facts-only comparison cards
- **Phase 8:** Source-change watcher (checksum diff) + re-verification queue
- **Phase 9:** Hindi/regional language + voice input
- **Phase 10:** INDmoney help-centre widget embed + analytics dashboard
- **Phase 11:** Service split (`ui`, `query-api`, `ingestion worker`) for scale/ops
