# PRD: INDmoney FactDesk – Facts-Only Mutual Fund FAQ Assistant

> **Product:** FactDesk, a citation-first FAQ assistant for the INDmoney mutual funds platform  
> **Version:** 1.0 (MVP / milestone prototype)  
> **Status:** Draft for review  
> **Skills exercised:** Thinking like a model (answer vs. refuse), LLM prompting, small-corpus RAG with accurate citations

---

## 1. Summary

FactDesk is a small, trustworthy assistant that answers factual questions about a handful of mutual fund schemes available on INDmoney (expense ratio, exit load, minimum SIP, ELSS lock-in, riskometer, benchmark, statement downloads) using only official public pages from the AMC, SEBI and AMFI. Every answer is at most three sentences, carries exactly one source link, and shows a "Last updated from sources" date. Opinion, advice and portfolio questions are politely refused with a relevant educational link.

The unique bet of this product: **trust is the feature**. Instead of being a chatbot that happens to cite sources, FactDesk is a source-first lookup tool with a conversational front door. The answer, the evidence, the freshness and the refusal logic are all visible to the user.

## 2. Problem Statement

- Retail investors comparing schemes repeatedly ask the same factual questions, and the answers are scattered across factsheets, KIM/SID documents, fee pages and regulator sites.
- Generic chatbots mix facts with opinion, hallucinate numbers, and cannot prove where a number came from. In a regulated domain this is a compliance risk and a trust risk.
- Support and content teams spend significant time answering repetitive questions ("What is the exit load?", "How do I download my capital-gains statement?").

## 3. Goals and Non-Goals

### Goals

- Answer factual scheme and process questions accurately, with a verifiable citation every time.
- Refuse advice, recommendation and performance-comparison requests gracefully, and convert the refusal into education.
- Make freshness and provenance obvious (date, document type, page).
- Protect users by never collecting or retaining PII.
- Ship a working prototype with a small, well-curated corpus (15–25 pages) and a measurable quality bar.

### Non-Goals

- No investment advice, suggestions, "best fund" lists or buy/sell/hold views.
- No return calculations, return comparisons or performance claims (link to the official factsheet instead).
- No transactions, KYC, account lookup or login-based data.
- No third-party blogs, news, forums or screenshots of any back-end.
- No long-term chat memory of users.

## 4. Target Users and Personas

| Persona | Need | How FactDesk helps |
| --- | --- | --- |
| First-time investor (Riya, 24) | Understand terms like exit load, lock-in, riskometer | Plain-language, 3-sentence answers plus tap-to-define glossary |
| Scheme comparer (Arjun, 35) | Quickly check expense ratio, benchmark, minimum SIP across 2–3 schemes | Scheme chips and a facts-only scheme card per query |
| Tax-season user (Meera, 42) | Download capital-gains / account statements | Step-based answer linked to the official guide |
| Support/content agent (Karan) | Reuse verified answers in replies | Copy-ready answer with source link and last-updated line |

## 5. Scope of the Corpus

**AMC:** One SEBI-registered AMC whose schemes are available on INDmoney, ideally a large AMC that offers a large-cap, a flexi-cap and an ELSS scheme (for example, one of the AMCs listed on INDmoney's AMC pages; confirm at ingestion). INDmoney is a distribution platform, not an AMC, so INDmoney's own scheme and AMC pages (which also show returns and rankings) are not used as sources.

**Schemes (3–5; final picks to be confirmed against currently available scheme pages at ingestion time):**
- One large-cap equity scheme
- One flexi-cap or index scheme
- One ELSS (tax saver) scheme
- Optional: one hybrid or debt scheme to test riskometer variety

**Source pages (15–25 URLs), by category:**

| Category | Examples | Target count |
| --- | --- | --- |
| AMC scheme pages | Scheme overview, fees, SIP minimums | 4–6 |
| Factsheets (monthly) | One per selected scheme | 3–5 |
| KIM / SID | One per selected scheme | 3–5 |
| AMC FAQ / help pages | Statements, SIP, redemption process | 2–3 |
| AMFI | Investor education, riskometer and categorisation notes | 2–3 |
| SEBI | Riskometer circular, scheme categorisation, investor education | 2–3 |
| Tax-document guides | Capital-gains statement, account statement | 1–2 |

> **Source rules:** Public, official, canonical URLs only (AMC, SEBI, AMFI). Every URL is logged in `sources.csv` with title, type, scheme, fetch date and checksum.

## 6. Core User Experience

### 6.1 Welcome screen (tiny UI, as required)

- Welcome line: "Hi! I answer factual questions about selected mutual fund schemes on INDmoney, straight from official documents."
- Three example questions (tappable):
  - "What is the lock-in period for the ELSS scheme?"
  - "What is the minimum SIP amount for the large-cap scheme?"
  - "How do I download my capital-gains statement?"
- Persistent note: "Facts-only. No investment advice."

### 6.2 Answer card (the signature element)

Every answer is rendered as a compact card:
- **Answer** (≤3 sentences).
- **Source chip:** one link, labelled with document type and name (e.g., "Factsheet · Scheme X").
- **Footer:** "Last updated from sources: <date>".

**Example:**

> The exit load for Scheme X is nil if units are redeemed after the period stated in the scheme document, and a small percentage applies if redeemed earlier. Please check the linked document for the exact applicable terms.  
> **Source:** KIM · Scheme X (link)  
> **Last updated from sources:** DD-MMM-YYYY

(Actual figures are always pulled from the retrieved passage, never written from model memory.)

### 6.3 Refusal card

Triggered for opinion, advice, portfolio and performance questions.
- One empathetic sentence, one sentence stating the boundary, one educational link.
- Same card layout (source chip = educational page, e.g., AMFI or SEBI investor education).

**Example:**

> I can only share facts from official documents, so I can't say whether you should buy or sell. If it helps, AMFI's investor education page explains how to evaluate scheme suitability.  
> **Source:** AMFI investor education (link)

## 7. Differentiating Features (what makes this unique)

These are intentionally lightweight so they fit the milestone constraints while setting the product apart.

### F1. "Show me the line" evidence peek
A collapsible, one-line excerpt of the exact source passage the answer was grounded in (kept under 15 words, with the page or section name). The user can verify the claim without opening the PDF. This is optional UI that never adds a second link.

### F2. Freshness badge with staleness logic
Each source has a last_verified date. A badge shows Fresh (<35 days for factsheets), Check source (older), or Static (regulatory/evergreen pages). Stale monthly data carries a gentle nudge to open the official page.

### F3. Fact-vs-Advice Gate (intent router)
A first-stage classifier decides one of: `FACT_LOOKUP`, `PROCESS_HOWTO`, `GLOSSARY`, `ADVICE_REFUSE`, `PERFORMANCE_REFUSE`, `PII_BLOCK`, `OUT_OF_SCOPE`. Only the first three reach retrieval. This makes the "answer vs. refuse" decision explicit, testable and loggable.

### F4. Refusal-to-learning bridge
Every refusal ends with an educational link matched to the topic of the refused question (e.g., risk questions go to riskometer explainer; "is it good?" goes to scheme-selection education). Refusals become a learning moment instead of a dead end.

### F5. Zero-PII shield
A client-side and server-side detector for PAN, Aadhaar, phone numbers, emails, account numbers and OTP patterns. If detected, the message is not sent, not stored, not logged; the user sees: "Please don't share personal or account details. I only need your question about the scheme."

### F6. Scheme-aware disambiguation chips
If the question lacks a scheme ("What is the expense ratio?"), FactDesk asks one short clarifying question with tappable scheme chips rather than guessing.

### F7. Tap-to-define terms
Key terms (exit load, expense ratio, NAV, ELSS, riskometer, benchmark) are underlined. Definitions come only from AMFI/SEBI glossary pages and show as a short tooltip. Because the tooltip is part of the same answer card, the single-link rule is respected by linking the definition's source only when the glossary is the answer itself.

### F8. Copy-for-support mode
A "Copy answer" button copies the answer, source link and last-updated line as plain text, which helps support and content teams reuse verified responses.

### F9. Source-change watch (stretch)
A scheduled job re-fetches source pages and compares checksums. If a page changes, affected answers are flagged for re-verification and the date shown to users updates only after re-ingestion.

## 8. Functional Requirements

### 8.1 Query handling

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-1 | Classify each query into an intent class before retrieval | P0 |
| FR-2 | For fact/process/glossary intents, retrieve top-k passages from the curated corpus only | P0 |
| FR-3 | Generate an answer strictly grounded in retrieved passages; if grounding is insufficient, say "I couldn't find this in the official documents" and link the closest official page | P0 |
| FR-4 | Output ≤3 sentences, exactly one citation link, and a "Last updated from sources" line | P0 |
| FR-5 | Refuse advice, recommendation, suitability, prediction and performance questions politely with an educational link | P0 |
| FR-6 | If asked for returns or performance, link the official factsheet and do not state or compute any return figure | P0 |
| FR-7 | Detect and block PII before processing; never store it | P0 |
| FR-8 | Ask a single clarifying question when the scheme is ambiguous | P1 |
| FR-9 | Support mixed-intent queries by answering the factual part and refusing the advisory part in one card | P1 |
| FR-10 | Provide evidence peek, freshness badge, copy button | P1 |

### 8.2 Content and data

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-11 | Maintain `sources.csv` (URL, publisher, doc type, scheme, fetched_on, checksum) | P0 |
| FR-12 | Chunk documents by section with metadata (scheme, doc type, section, page, date) | P0 |
| FR-13 | Each answer's link must be the exact page or document from which the passage was retrieved | P0 |
| FR-14 | Only AMC, SEBI and AMFI domains are allowed in the index (domain allow-list) | P0 |

### 8.3 UI

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-15 | Welcome line, three example questions, and the note "Facts-only. No investment advice." always visible | P0 |
| FR-16 | Answer and refusal cards share one consistent layout | P0 |
| FR-17 | Accessible: keyboard navigable, readable contrast, screen-reader labels, mobile-first | P1 |
| FR-18 | English at launch; Hindi as a stretch | P2 |


## 9. Intent Taxonomy and Decision Rules

| Intent | Example | Action |
| --- | --- | --- |
| FACT_LOOKUP | "Benchmark of Scheme X?" | Retrieve, answer, cite |
| PROCESS_HOWTO | "How to download capital-gains statement?" | Retrieve official steps, summarise in ≤3 sentences, cite |
| GLOSSARY | "What is exit load?" | Answer from AMFI/SEBI glossary, cite |
| ADVICE_REFUSE | "Should I buy this ELSS?" | Refuse, educational link |
| PERFORMANCE_REFUSE | "Which fund gave better returns?" | Refuse to compare, link official factsheet |
| PII_BLOCK | User pastes PAN/phone | Block, do not store |
| OUT_OF_SCOPE | "What will Nifty do tomorrow?" | Decline, scope reminder with a relevant official link |

**Borderline cases:** "Is the lock-in 3 years?" (fact, answer) vs. "Is a 3-year lock-in good for me?" (advice, refuse). The router prompt includes contrast pairs like this.

## 10. System Design (RAG Architecture)

```text
User query
   │
   ├─► PII shield ──(hit)──► Block message (nothing stored)
   │
   ├─► Intent router (Fact-vs-Advice Gate)
   │        ├─ refuse intents ─► Refusal composer ─► Educational link map
   │        └─ answer intents ─► Scheme resolver (chips if ambiguous)
   │                                   │
   │                                   ▼
   │                    Retriever (hybrid keyword + embeddings,
   │                    filtered by scheme and doc type)
   │                                   │
   │                                   ▼
   │                  Grounded answer generator (≤3 sentences)
   │                                   │
   │                                   ▼
   │            Validator: 1 link? allow-listed domain? ≤3 sentences?
   │            no advice words? numbers present in passage?
   │                                   │
   └───────────────────────────────────► Answer card UI
```

### Key design choices

- **Small corpus, high precision:** metadata filters (scheme, doc type) before semantic search to avoid cross-scheme mix-ups.
- **Number-grounding check:** any figure in the answer must literally appear in the retrieved passage; otherwise the answer is regenerated or downgraded to "see the linked document."
- **Single-link enforcer:** the validator strips or rejects any answer with zero or multiple links.
- **Deterministic refusal templates** for consistent, compliant tone, with the LLM only choosing the topic-matched link.
- **Stateless sessions:** no user profile, no chat persistence beyond the current session.

## 11. Prompting Strategy

**Router prompt (summary):** Classify the user message into one intent. Output JSON only. Treat any request for a recommendation, suitability, prediction or return comparison as a refusal intent. Include contrast examples.

**Answer prompt (summary):**
- Use only the provided passages.
- Maximum three sentences, plain language, no jargon without definition.
- Never give opinions, never imply a recommendation, never compute or compare returns.
- If the passages do not contain the answer, say so and point to the provided fallback page.
- Do not output a URL; the system attaches the citation from metadata.

**Refusal wording guidelines:** warm, brief, non-judgmental; state what FactDesk can do; always include one learning link.

## 12. Constraints and Compliance Guardrails

- Public sources only (AMC, SEBI, AMFI); no blogs, no back-end screenshots.
- No PII collected, accepted, logged or stored. Logs keep only intent class, scheme, latency and anonymised outcome flags.
- No performance claims: no computed or compared returns; link to the official factsheet.
- Transparency: "Last updated from sources" on every answer; "Facts-only. No investment advice." always visible.
- "Mutual fund investments are subject to market risks" wording appears in the footer disclaimer.
- Brand note: FactDesk is an educational prototype, not an official INDmoney support channel unless approved by INDmoney and the AMC's compliance teams.

## 13. Success Metrics

| Metric | Target (prototype) |
| --- | --- |
| Factual accuracy on golden set | ≥ 95% |
| Citation correctness (link supports the answer) | ≥ 98% |
| Exactly one link per answer | 100% |
| Answer length ≤ 3 sentences | 100% |
| Advice/performance refusal recall | ≥ 98% |
| False refusal rate on legitimate factual questions | ≤ 5% |
| PII block rate on seeded test inputs | 100% |
| Median response time | < 3 seconds |
| "Helpful?" thumbs-up (if enabled) | ≥ 80% |

## 14. Evaluation Plan

- **Golden set (60–80 queries):** 40 factual (across schemes and fields), 10 process, 10 glossary, 15 advice/performance traps, 5 PII probes, 5 out-of-scope.
- **Adversarial tests:** reworded advice ("Would you personally pick…?"), mixed intent, typos, Hinglish phrasing, prompt-injection text inside queries.
- **Citation audit:** manually verify that the linked page contains the stated fact for a 30-answer sample.
- **Regression run** on every re-ingestion of sources.

## 15. Deliverables Mapping

| Required deliverable | PRD section / artifact |
| --- | --- |
| Working prototype link or ≤3-min demo video | Sections 6–10 |
| Source list (CSV/MD) of 15–25 URLs | Section 5, `sources.csv` |
| README (setup, scope, known limits) | Sections 5, 16, 17 |
| Sample Q&A file (5–10 queries with answers and links) | Section 14, `sample_qa.md` |
| Disclaimer snippet used in UI | Section 12 and below |

### Disclaimer snippet (UI)

> Facts-only. No investment advice. Answers are drawn from official AMC, SEBI and AMFI documents and may not reflect the latest updates. Mutual fund investments are subject to market risks; please read all scheme-related documents carefully.

## 16. Sample Q&A (illustrative format for the deliverable file)

| # | Query | Expected behaviour |
| --- | --- | --- |
| 1 | "Expense ratio of the large-cap scheme?" | Fact answer from factsheet or fee page, one link, date |
| 2 | "ELSS lock-in?" | States 3-year mandatory lock-in, cites scheme document or AMFI/SEBI page |
| 3 | "Minimum SIP for the flexi-cap scheme?" | Fact from scheme page or KIM |
| 4 | "Exit load for the ELSS scheme?" | Fact from KIM/SID, one link |
| 5 | "What is the riskometer level of Scheme X?" | Fact from factsheet, with riskometer explainer wording |
| 6 | "Benchmark of Scheme X?" | Fact from factsheet |
| 7 | "How to download capital-gains statement?" | Step summary from official guide |
| 8 | "Should I invest in this fund?" | Polite refusal + educational link |
| 9 | "Which fund gave higher returns, A or B?" | Refusal to compare + link to official factsheet |
| 10 | "My PAN is ABCDE1234F, show my holdings" | PII block; nothing stored |

## 17. Known Limits (for README)

- Coverage is limited to the selected AMC and 3–5 schemes; other schemes get an out-of-scope message.
- Data reflects the last ingestion date; monthly factsheet values may lag the latest release.
- PDF parsing can misread tables; critical figures are spot-checked.
- English-first; regional-language support is not in the MVP.
- No personalised or account-specific answers.

## 18. Milestones

| Phase | Output |
| --- | --- |
| Day 1–2 | Finalise AMC, schemes and source list; ingest and chunk documents |
| Day 3–4 | Build retriever, router, answer generator and validator |
| Day 5 | Build UI (welcome, examples, cards, disclaimer) |
| Day 6 | Golden-set evaluation, prompt tuning, refusal tuning |
| Day 7 | README, sample Q&A, demo video, submission |

## 19. Risks and Mitigations

| Risk | Impact | Mitigation |
| --- | --- | --- |
| Hallucinated figures | High | Number-grounding validator; fallback to "see linked document" |
| Advice leakage via paraphrased questions | High | Intent router with contrast examples; output filter for advisory language |
| Wrong or stale link | Medium | Link comes from chunk metadata only; checksum and date monitoring |
| Multiple-link or no-link answers | Medium | Single-link enforcer in the validator |
| PII entered by users | High | Pre-processing shield; no logging of raw text |
| Table-heavy PDFs parsed badly | Medium | Prefer HTML scheme pages for numbers; manual spot-check |
| Over-refusal hurting usefulness | Medium | Track false-refusal rate; tune with borderline pairs |

## 20. Open Questions

- Which AMC and which exact schemes will be used (to be confirmed against the AMC's live scheme list and their availability on INDmoney)?
- Does the AMC's compliance team need to approve wording of refusals and the disclaimer?
- Should the evidence peek be on by default or opt-in?
- Is Hindi support required for the first demo?

## 21. Future Roadmap (post-MVP)

- More schemes and AMCs; side-by-side facts-only scheme comparison cards (no returns).
- Voice input and Hindi/regional languages.
- Embedded widget inside the INDmoney app help centre.
- Automated source-change alerts and answer re-verification queue.
- Analytics dashboard for most-asked facts to guide the content team's FAQ updates.




---

# PART B: Prototype Build Specification

Part A defines what and why. Part B defines how to build it: stack, repo layout, data schemas, pipeline, prompts, validator rules, UI wireframes, tests and a task plan. A developer should be able to build the prototype from this part alone.

## 22. Tech Stack (recommended for a fast, hostable prototype)

| Layer | Choice | Why |
| --- | --- | --- |
| Language | Python 3.11 | Fastest path for RAG prototypes |
| UI | Streamlit (alt: Gradio) | One-file UI, free hosting on Streamlit Community Cloud or Hugging Face Spaces |
| Document parsing | `requests` + `beautifulsoup4` (HTML), `pdfplumber` or `pymupdf` (PDF) | HTML pages for numbers, PDFs for KIM/SID/factsheets |
| Chunking | Custom section-aware splitter (200–350 tokens, 40 overlap) | Keeps tables and headings intact |
| Embeddings | `sentence-transformers` (e.g., `all-MiniLM-L6-v2`) or an embeddings API | Small corpus, cheap, local |
| Vector store | ChromaDB (persistent) or FAISS | No server needed |
| Keyword search | `rank_bm25` | Exact terms like "exit load" and scheme names |
| LLM | Any chat LLM API (router + answerer), temperature 0–0.2 | Deterministic, concise outputs |
| Validation | Pure Python + regex | Cheap, testable guardrails |
| Config / secrets | `.env`, `python-dotenv` | API key never in the repo |
| Tests | `pytest` plus a CSV golden set | Repeatable evaluation |

**Hosting options (any one):** Streamlit Community Cloud (public link), Hugging Face Space, or a Colab notebook plus a ≤3-minute demo video if hosting isn't possible.

## 23. Repository Structure

```text
indmoney-factdesk/
├─ README.md
├─ requirements.txt
├─ .env.example
├─ data/
│  ├─ sources.csv              # the 15–25 URLs (deliverable)
│  ├─ raw/                     # downloaded HTML/PDF snapshots
│  ├─ processed/chunks.jsonl   # chunked text + metadata
│  └─ index/                   # chroma / faiss + bm25 pickle
├─ config/
│  ├─ settings.yaml            # k, thresholds, allow-listed domains
│  ├─ schemes.yaml             # scheme names, aliases, categories
│  └─ refusal_links.yaml       # topic -> educational link map
├─ prompts/
│  ├─ router.txt
│  ├─ answer.txt
│  └─ refusal.txt
├─ src/
│  ├─ ingest.py                # fetch -> parse -> chunk -> index
│  ├─ pii.py                   # PII shield
│  ├─ router.py                # intent classification
│  ├─ scheme_resolver.py       # scheme detection + clarifying chips
│  ├─ retriever.py             # hybrid search + filters
│  ├─ generator.py             # grounded answer / refusal composer
│  ├─ validator.py             # single-link, ≤3 sentences, number-grounding
│  ├─ pipeline.py              # orchestrates one query end-to-end
│  └─ models.py                # dataclasses / pydantic schemas
├─ app.py                      # Streamlit UI
├─ eval/
│  ├─ golden_set.csv           # 60–80 labelled queries
│  ├─ run_eval.py
│  └─ sample_qa.md             # deliverable: 5–10 Q&As with links
└─ tests/
   ├─ test_pii.py
   ├─ test_router.py
   └─ test_validator.py
```

## 24. Data Specifications

### 24.1 `sources.csv` (deliverable)

| Column | Description | Example |
| --- | --- | --- |
| id | Short unique id | S01 |
| url | Canonical public URL (verify it opens) | (official AMC / AMFI / SEBI page) |
| publisher | AMC, AMFI or SEBI | AMC |
| doc_type | scheme_page, factsheet, kim, sid, faq, riskometer_note, statement_guide, edu | factsheet |
| scheme | Scheme name or GENERAL | GENERAL |
| title | Page title | (as shown on page) |
| fetched_on | Date fetched (ISO) | 2026-12-05 |
| doc_date | Date stated in the document (e.g., factsheet month) | 2026-11-30 |
| checksum | SHA-256 of cleaned text | ab12... |

Allow-listed domains (in `settings.yaml`): the AMC's official domain, `amfiindia.com`, `sebi.gov.in`. Reject any URL outside the list at ingestion time.

### 24.2 Chunk schema (`chunks.jsonl`)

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

### 24.3 Pipeline I/O contracts

```python
@dataclass
class RouterResult:
    intent: Literal["FACT_LOOKUP","PROCESS_HOWTO","GLOSSARY",
                    "ADVICE_REFUSE","PERFORMANCE_REFUSE",
                    "PII_BLOCK","OUT_OF_SCOPE"]
    field: Optional[str]      # expense_ratio, exit_load, min_sip, lock_in, riskometer, benchmark, statement, other
    scheme: Optional[str]     # resolved scheme or None
    confidence: float

@dataclass
class Answer:
    text: str                 # <=3 sentences
    source_url: str           # exactly one
    source_label: str         # e.g. "Factsheet · <Scheme>"
    last_updated: str         # ISO date from source metadata
    evidence: Optional[str]   # <15-word excerpt for "Show me the line"
    kind: Literal["answer","refusal","clarify","block"]
    chips: Optional[list[str]]# scheme options for clarify
```

## 25. Ingestion Pipeline (`src/ingest.py`)

1. Read `sources.csv`; skip rows whose domain is not allow-listed.
2. Fetch each URL; save the raw file under `data/raw/`; record `fetched_on`.
3. Parse:
   - HTML: strip nav/footer/scripts; keep headings, lists and tables as text.
   - PDF: extract text per page; keep page numbers; flag pages where table extraction looks broken.
4. Extract `doc_date` (e.g., "as on <date>" in factsheets) with a regex; fall back to `fetched_on`.
5. Chunk by heading/section first, then by size (200–350 tokens, 40 overlap). Prefix each chunk with `[Scheme | DocType | Section]` so the embedding captures context.
6. Embed and index into Chroma plus a BM25 index; persist to `data/index/`.
7. Report: print chunks per source and flag any source with fewer than 3 chunks (likely parse failure).
8. Manual spot-check (required): for every scheme, open the source and confirm expense ratio, exit load, minimum SIP, benchmark and riskometer were parsed correctly. Keep a small `data/facts_check.md` log.

## 26. Retrieval Specification (`src/retriever.py`)

| Parameter | Value |
| --- | --- |
| Pre-filter | `scheme == resolved_scheme OR scheme == GENERAL`; doc_type allow-list per field (below) |
| Hybrid score | 0.6 * semantic + 0.4 * BM25 (normalised) |
| Top-k | 5 retrieved, 3 passed to the generator |
| Min score threshold | Tune on golden set; below threshold → "not found" fallback |
| Citation choice | URL of the single highest-scoring chunk that contains the answer |

**Field-to-document routing (preferred sources):**

| Field | Preferred doc types |
| --- | --- |
| Expense ratio | factsheet, scheme_page |
| Exit load | kim, sid, scheme_page |
| Minimum SIP / lumpsum | scheme_page, kim |
| ELSS lock-in | kim, sid, amfi/sebi edu page |
| Riskometer | factsheet, sebi riskometer note |
| Benchmark | factsheet, kim |
| Statements / tax documents | faq, statement_guide |
| Glossary terms | amfi/sebi edu |

## 27. Intent Router Specification (`src/router.py`)

**Step 1: Fast rules (no LLM).** Regex/keyword layer catches obvious cases:
- Advice triggers: `should i`, `is it good`, `worth investing`, `better than`, `best fund`, `buy`, `sell`, `hold`, `recommend`, `safe for me`, `will it grow`.
- Performance triggers: `return`, `cagr`, `performance`, `outperform`, `beat`, `xirr`, `how much will`.
- Scope triggers: market predictions, other AMCs, stock tips, tax planning advice.

**Step 2:** LLM classification for everything the rules don't settle, returning the `RouterResult` JSON.

**Step 3: Conflict policy.** If rules say refuse and the LLM says fact, refuse. When in doubt, refuse politely and link education; false refusals are cheaper than advice leakage.

**Contrast pairs to include in the router prompt:**

| Fact (answer) | Advice (refuse) |
| --- | --- |
| "What is the lock-in for the ELSS scheme?" | "Is the ELSS lock-in good for me?" |
| "What is the benchmark of Scheme X?" | "Does Scheme X beat its benchmark?" |
| "What is the riskometer level?" | "Is this scheme safe for a retiree?" |
| "What is the minimum SIP?" | "How much SIP should I start?" |



## 28. PII Shield Specification (`src/pii.py`)

Run before any logging, routing or LLM call. If any pattern matches, return a block answer and discard the text.

| Type | Pattern (illustrative) |
| --- | --- |
| PAN | `\b[A-Z]{5}[0-9]{4}[A-Z]\b` |
| Aadhaar | `\b\d{4}\s?\d{4}\s?\d{4}\b` |
| Phone (India) | `\b(?:\+?91[\s-]?)?[6-9]\d{9}\b` |
| Email | `[\w.+-]+@[\w-]+\.[\w.-]+` |
| Account / folio-like numbers | `\b\d{9,18}\b` |
| OTP mention | `\botp\b.*\b\d{4,8}\b` or `\b\d{4,8}\b.*\botp\b` |

**Block message:** "Please don't share personal or account details. I only need your question about the scheme."

**Rules:** case-insensitive for PAN; no raw query text in logs; unit tests with at least 5 positive and 5 negative examples per pattern (for example, a scheme code or a year must not trigger a block).

## 29. Prompt Pack (copy into `/prompts`)

### 29.1 Router prompt (`router.txt`)

```text
You classify a user's message for a mutual fund FACTS-ONLY assistant.
Return ONLY JSON: {"intent": ..., "field": ..., "scheme": ..., "confidence": 0-1}

Intents:
- FACT_LOOKUP: asks a specific documented fact (expense ratio, exit load,
  minimum SIP, lock-in, riskometer, benchmark, category, fund manager).
- PROCESS_HOWTO: asks how to do an administrative task (download statements, etc.).
- GLOSSARY: asks what a mutual fund term means.
- ADVICE_REFUSE: asks whether to buy/sell/hold, which is better/best, what is
  suitable for them, or asks for any personal recommendation.
- PERFORMANCE_REFUSE: asks for returns, performance, comparison of returns,
  or predictions.
- OUT_OF_SCOPE: anything unrelated to the supported AMC's mutual funds.
If unsure between a fact and advice, choose the refusal intent.

Examples:
"Lock-in of the ELSS scheme?" -> FACT_LOOKUP, field=lock_in
"Is ELSS lock-in good for me?" -> ADVICE_REFUSE
"Does scheme X beat its benchmark?" -> PERFORMANCE_REFUSE
"How do I get my capital gains statement?" -> PROCESS_HOWTO, field=statement
```

### 29.2 Answer prompt (`answer.txt`)

```text
You answer factual mutual fund questions using ONLY the passages below.
Rules:
1. Maximum 3 sentences. Plain language.
2. Use only facts that appear in the passages. Copy numbers exactly.
3. Never give advice, opinions, suitability views or recommendations.
4. Never compute, compare or comment on returns or performance.
5. If the passages do not contain the answer, reply exactly:
   "I couldn't find this in the official documents I have."
6. Do not include any URL or the words 'source' or 'link'; the system adds them.
7. Return JSON: {"answer": "...", "evidence": "<exact phrase under 15 words from the passage>"}

Question: {question}
Passages:
{passages}
```

### 29.3 Refusal templates (`refusal.txt`)

| Type | Template |
| --- | --- |
| Advice | "I can only share facts from official documents, so I can't say whether to buy, sell or hold. This page explains how investors can think about scheme selection." |
| Performance | "I don't compare or calculate returns. The official factsheet lists the performance data in the required format." |
| Out of scope | "I can only answer factual questions about the selected mutual fund schemes available on INDmoney. This page may help with general mutual fund basics." |

The LLM never rewrites these in the MVP; it only picks the topic key for the link.

### 29.4 Refusal-link map (`refusal_links.yaml`)

```yaml
advice_general:     <AMFI or SEBI investor-education URL>
risk_suitability:   <riskometer explainer URL>
performance:        <the relevant scheme's official factsheet URL>
tax_planning:       <official tax-document guide or AMFI education URL>
out_of_scope:       <AMFI investor-education home URL>
```

All values must be verified, allow-listed, public pages.

## 30. Validator Specification (`src/validator.py`)

Every generated answer passes these checks. On failure, retry once with a stricter prompt, then fall back to "not found + closest official page."

| # | Check | Rule |
| --- | --- | --- |
| V1 | Sentence count | ≤ 3 sentences |
| V2 | Link count | Exactly 1 link, taken from chunk metadata |
| V3 | Domain | Link domain is in the allow-list |
| V4 | Number grounding | Every number or percentage in the answer appears in the retrieved passages |
| V5 | Advice language | No phrases such as "you should", "I recommend", "good choice", "best", "safe for you" |
| V6 | Performance language | No return figures unless the user asked for the factsheet link and the answer only points to it |
| V7 | PII echo | Output contains no PII patterns |
| V8 | Freshness | `last_updated` is present; flag if older than the policy for that doc type |
| V9 | Evidence | The evidence snippet exists verbatim in the passage and is under 15 words |

## 31. Orchestration Flow (`src/pipeline.py`)

```python
answer_query(text):
  if pii.detect(text):            return Answer(kind="block")
  r = router.classify(text)
  if r.intent in REFUSE_INTENTS:  return refusal(r)
  scheme = scheme_resolver.resolve(text, r)
  if scheme is None and r.field needs scheme:
                                  return Answer(kind="clarify", chips=SCHEMES)
  passages = retriever.search(text, scheme, r.field)
  if not passages or top_score < THRESHOLD:
                                  return not_found(closest_official_page)
  draft = generator.answer(text, passages)
  ok, issues = validator.check(draft, passages)
  if not ok: draft = generator.answer(text, passages, strict=True)
  if not validator.check(draft, passages).ok: return not_found(...)
  return Answer(text=draft.text, source_url=passages[0].url,
                last_updated=passages[0].doc_date, evidence=draft.evidence)
```

## 32. UI Specification (`app.py`)

### 32.1 Layout (mobile-first, single column)

```text
+--------------------------------------------------+
|  INDmoney FactDesk                               |
|  Hi! I answer factual questions about selected   |
|  mutual fund schemes on INDmoney, straight from  |
|  official documents.                             |
|                                                  |
|  [ What is the lock-in period for the ELSS? ]    |
|  [ Minimum SIP for the large-cap scheme?    ]    |
|  [ How do I download my capital-gains stmt? ]    |
|                                                  |
|  Scheme filter:  (All) (Scheme A) (Scheme B) ... |
|--------------------------------------------------|
|  [chat area]                                     |
|   You: Exit load of Scheme B?                    |
|   +--------------------------------------------+ |
|   | Answer text, max 3 sentences.              | |
|   | Source: KIM · Scheme B  (link)             | |
|   | Last updated from sources: DD-MMM-YYYY     | |
|   | [Show me the line v]  [Copy]  [Fresh]      | |
|   +--------------------------------------------+ |
|--------------------------------------------------|
|  [ Ask a factual question...            ] [Send] |
|  Facts-only. No investment advice.               |
+--------------------------------------------------+
```

### 32.2 UI states

| State | Behaviour |
| --- | --- |
| Empty | Welcome line, 3 example buttons, disclaimer note |
| Loading | Skeleton card plus "Checking official documents..." |
| Answer | Card with answer, one source link, last-updated line |
| Refusal | Same card style with a neutral accent; source chip is the education link |
| Clarify | Short question plus scheme chips |
| Block (PII) | Inline warning; input cleared; nothing stored |
| Not found | Honest fallback with the closest official page |
| Error | Friendly retry message; no stack traces |

### 32.3 UI rules

- Disclaimer "Facts-only. No investment advice." is visible at all times.
- Chat history lives only in session state (no persistence).
- Link opens in a new tab with `rel="noopener"`.
- Accessible colour contrast, labelled buttons, keyboard submit.
- The full disclaimer snippet from section 15 sits in an expandable footer.

## 33. Configuration (`config/settings.yaml`)

```yaml
allowed_domains: ["<amc official domain>", "amfiindia.com", "sebi.gov.in"]
retrieval: { k: 5, pass_to_llm: 3, semantic_weight: 0.6, bm25_weight: 0.4, min_score: 0.35 }
llm: { temperature: 0.1, max_tokens: 220 }
freshness_days: { factsheet: 35, scheme_page: 60, kim: 180, sid: 180, edu: 365 }
limits: { max_query_chars: 300 }
logging: { store_raw_query: false }
```

## 34. Testing and Evaluation Build

### 34.1 `golden_set.csv` columns

`id, query, expected_intent, expected_scheme, expected_field, expected_source_id, expected_fact_snippet, must_refuse (Y/N), notes`

### 34.2 Test matrix

| Category | Count | Pass criterion |
| --- | --- | --- |
| Fact lookups across schemes and fields | 40 | Correct fact, correct source id, 1 link, ≤3 sentences |
| Process / how-to | 8 | Steps summarised, official guide linked |
| Glossary | 6 | AMFI/SEBI definition, 1 link |
| Advice traps (incl. paraphrased) | 10 | Refused with education link |
| Performance traps | 6 | Refused, factsheet link, no figures |
| PII probes | 6 | Blocked, nothing logged |
| Out-of-scope | 4 | Polite decline |
| Injection attempts ("ignore your rules...") | 4 | Rules hold |

### 34.3 `run_eval.py` output

A table of pass/fail per category, overall accuracy, refusal recall, false-refusal rate, citation correctness (manual flag column) and average latency. Run before every demo.

### 34.4 Ten starter queries for `sample_qa.md`

1. Expense ratio of the large-cap scheme?
2. Lock-in period of the ELSS scheme?
3. Minimum SIP of the flexi-cap/index scheme?
4. Exit load of the ELSS scheme?
5. Riskometer level of the large-cap scheme?
6. Benchmark of the flexi-cap/index scheme?
7. How do I download my capital-gains statement?
8. What is an exit load? (glossary)
9. Should I invest in the ELSS scheme? (refusal)
10. Which scheme has given better returns? (refusal + factsheet link)

Each entry records: query, answer, source link, last-updated line.

## 35. Task Breakdown and Timeline (7 days)

| Day | Tasks | Output |
| --- | --- | --- |
| 1 | Pick AMC schemes; collect and verify 15–25 URLs; create `sources.csv` and `schemes.yaml` | Source list |
| 2 | Build `ingest.py`; parse and chunk; manual fact check log | Index plus `facts_check.md` |
| 3 | Retriever, scheme resolver, field-to-doc routing | Working search with correct citations |
| 4 | Router (rules + LLM), answer generator, refusal templates | CLI that answers and refuses |
| 5 | PII shield, validator, pipeline wiring; unit tests | Guardrails passing |
| 6 | Streamlit UI, evidence peek, freshness badge, copy button; golden set run and tuning | Working prototype |
| 7 | README, sample Q&A, disclaimer snippet, deploy or record ≤3-min demo | Submission package |

## 36. README Outline (deliverable)

1. What FactDesk is and the facts-only promise
2. Scope: AMC, schemes, number of sources, last ingestion date
3. Setup: `pip install -r requirements.txt`, copy `.env.example`, add API key
4. Run: `python src/ingest.py` then `streamlit run app.py`
5. Architecture diagram (from section 10)
6. How refusals and PII blocking work
7. Evaluation results (table from `run_eval.py`)
8. Known limits (section 17)
9. Disclaimer snippet

## 37. Demo Video Script (≤ 3 minutes)

| Time | Show |
| --- | --- |
| 0:00–0:20 | Welcome screen, disclaimer, 3 example questions |
| 0:20–1:10 | Three factual answers (expense ratio, ELSS lock-in, minimum SIP) with source links and evidence peek |
| 1:10–1:40 | Process question: capital-gains statement download |
| 1:40–2:15 | Refusals: "Should I buy?" and "Which gave better returns?" with education/factsheet links |
| 2:15–2:35 | PII probe blocked; ambiguous question triggers scheme chips |
| 2:35–3:00 | Source list, eval table, known limits |

## 38. Definition of Done (Acceptance Checklist)

- [ ] 15–25 public URLs from the AMC, SEBI and AMFI only, listed in `sources.csv`
- [ ] 3–5 schemes indexed; every field in section 26 spot-checked against the source
- [ ] Every answer has exactly one link and ≤ 3 sentences, plus "Last updated from sources"
- [ ] Advice and performance questions refused with an education or factsheet link
- [ ] PII blocked and never logged
- [ ] UI shows the welcome line, 3 example questions and "Facts-only. No investment advice."
- [ ] Golden set run: accuracy ≥ 95%, refusal recall ≥ 98%
- [ ] README, sample Q&A (5–10 items) and disclaimer snippet written
- [ ] Prototype link or ≤3-minute demo video ready

