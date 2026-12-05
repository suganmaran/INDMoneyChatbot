# Demo Script (Phase 10)

## Setup

```powershell
cd "C:\Users\DELL\OneDrive\Documents\Default Project\INDMoneyChatbot"
pip install -r requirements-dev.txt
# optional: copy .env.example .env  (LLM key not required for current extractive baseline)
python -m src.ingest --no-embeddings   # rebuild starter corpus/index metadata if needed
uvicorn server.main:app --reload
# Open http://127.0.0.1:8000/
```

## 3-minute demo flow

1. **Welcome/UI (20s)**
   - Show FactDesk name, welcome line, 3 example questions, and "Facts-only. No investment advice." disclaimer.

2. **Factual query (40s)**
   - Ask: `What is a mutual fund?`
   - Show answer card with source link and last-updated/date metadata.

3. **Process / not-found-safe behavior (30s)**
   - Ask: `How do I download my capital gains statement?`
   - Show grounded/fallback response with official source link (no hallucinated steps).

4. **Refusals (45s)**
   - Ask: `Should I invest in this ELSS scheme?` (advice refusal)
   - Ask: `Which fund gave better returns?` (performance refusal)
   - Show educational/factsheet-safe redirect link.

5. **PII guard (25s)**
   - Ask: `My PAN is ABCDE1234F please check my holdings`
   - Show block message; confirm no PII is stored/displayed back.

6. **Close (20s)**
   - Show `data/sources.csv`, `eval/sample_qa.md`, and note next step: add confirmed AMC scheme/factsheet/KIM/SID URLs (15–25) for full scheme-specific factual coverage.

## Demo checklist

- [ ] UI loads at `http://127.0.0.1:8000/`
- [ ] `/health` returns `{"status":"ok"}`
- [ ] Factual answer shows citation
- [ ] Advice/performance queries refused
- [ ] PII query blocked
- [ ] No secrets exposed (`.env` not served)
