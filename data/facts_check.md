# Facts Check Log (Phase 1)

This log records manual spot-checks of critical facts against official source documents.

## Status

- Ingestion pipeline: **implemented** (`python -m src.ingest`)
- Current indexed corpus: **4 general AMFI/SEBI education pages** (starter corpus)
- AMC scheme-specific sources: **PENDING confirmation** (AMC + 3–5 schemes)

## Pending (required before Phase 2/3 factual QA)

Add 11–21 more allow-listed AMC/SEBI/AMFI URLs to `data/sources.csv` (total 15–25), including:

- [ ] 4–6 AMC scheme pages (scheme overview, fees, SIP minimums)
- [ ] 3–5 Factsheets (one per selected scheme)
- [ ] 3–5 KIM/SID docs (one per selected scheme)
- [ ] 2–3 AMC FAQ/help pages (statements, SIP, redemption)
- [ ] 1–2 Tax-document guides (capital gains / account statement)

Also update `config/schemes.yaml` and `config/settings.yaml` with the selected AMC domain.

## Spot-check table (fill after AMC scheme sources are ingested)

| Scheme | Expense ratio | Exit load | Minimum SIP | Benchmark | Riskometer | Source verified | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| TBD Large Cap | ☐ | ☐ | ☐ | ☐ | ☐ | ☐ |  |
| TBD Flexi/Index | ☐ | ☐ | ☐ | ☐ | ☐ | ☐ |  |
| TBD ELSS | ☐ | ☐ | ☐ | ☐ | ☐ | ☐ |  |

## Ingestion notes (starter run)

- S01 AMFI Investor Corner: parsed OK (13 chunks)
- S02 SEBI Investor Charter: parsed OK (118 chunks)
- S03 AMFI Home: parsed OK but small (2 chunks) - consider replacing with richer AMFI education page
- S04 SEBI Investor Website Home: parsed OK (6 chunks)

Re-run after source updates:

```bash
python -m src.ingest
# or skip embeddings if model/deps not installed:
python -m src.ingest --no-embeddings
```
