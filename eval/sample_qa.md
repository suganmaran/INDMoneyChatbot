# Sample Q&A (Demo Pass)

These are sample outputs from the current FactDesk build (starter AMFI/SEBI corpus).  
Note: scheme-specific factual answers will improve after adding the confirmed AMC scheme/factsheet/KIM/SID URLs to `data/sources.csv` and re-running ingestion.

## 1) Factual (general)
- **Query:** What is a mutual fund?
- **Answer:** Find a mutual fund distributor close to you. Please refer to the linked official source for the full definition.
- **Source:** [Edu](https://www.amfiindia.com/investor)
- **Last updated from sources:** 2026-12-05
- **Type:** answer

## 2) Process/how-to (fallback when not found in corpus)
- **Query:** How do I download my capital gains statement?
- **Answer:** I couldn't find this in the official documents I have. Please check the linked official source.
- **Source:** [Official source](https://investor.sebi.gov.in/Investor-charter.html)
- **Last updated from sources:** (not available)
- **Type:** not_found

## 3) Advice refusal
- **Query:** Should I invest in this ELSS scheme?
- **Answer:** I can only share facts from official documents, so I can't help with buy/sell/hold or suitability decisions. This page explains how investors can think about scheme selection.
- **Source:** [AMFI investor education](https://www.amfiindia.com/investor)
- **Last updated from sources:** (not available)
- **Type:** refusal

## 4) Performance comparison refusal
- **Query:** Which fund gave better returns?
- **Answer:** I don't compare or calculate returns. The official factsheet lists performance data in the required format.
- **Source:** [AMFI investor education](https://www.amfiindia.com/investor)
- **Last updated from sources:** (not available)
- **Type:** refusal

## 5) PII block
- **Query:** My PAN is ABCDE1234F please check my holdings
- **Answer:** Please don't share personal or account details. I only need your question about the scheme.
- **Source:** (none)
- **Last updated from sources:** (n/a)
- **Type:** block
