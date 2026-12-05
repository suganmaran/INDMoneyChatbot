"""Hybrid retriever (Phase 2/5).

Loads chunk metadata and indexes (BM25 + optional embeddings), applies
scheme/doc-type filters, and returns ranked passages with citation metadata.
"""

from __future__ import annotations

import argparse
import json
import math
import pickle
import re
from pathlib import Path
from typing import Any, Optional

import yaml

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_CHUNKS = BASE_DIR / "data" / "processed" / "chunks.jsonl"
DEFAULT_INDEX_DIR = BASE_DIR / "data" / "index"
DEFAULT_SETTINGS = BASE_DIR / "config" / "settings.yaml"

# Field -> preferred doc types (from PRD/architecture)
FIELD_DOC_PREFS: dict[str, list[str]] = {
    "expense_ratio": ["factsheet", "scheme_page"],
    "exit_load": ["kim", "sid", "scheme_page"],
    "min_sip": ["scheme_page", "kim"],
    "minimum_sip": ["scheme_page", "kim"],
    "lumpsum": ["scheme_page", "kim"],
    "lock_in": ["kim", "sid", "edu", "riskometer_note"],
    "elss_lock_in": ["kim", "sid", "edu", "riskometer_note"],
    "riskometer": ["factsheet", "riskometer_note", "edu"],
    "benchmark": ["factsheet", "kim", "scheme_page"],
    "statement": ["faq", "statement_guide", "edu"],
    "tax_documents": ["faq", "statement_guide", "edu"],
    "glossary": ["edu"],
    "other": [],
}

# Simple query expansion hints for better lexical/semantic recall.
FIELD_QUERY_HINTS: dict[str, str] = {
    "expense_ratio": "expense ratio total expense ratio TER",
    "exit_load": "exit load redemption charge",
    "min_sip": "minimum SIP instalment amount",
    "minimum_sip": "minimum SIP instalment amount",
    "lock_in": "lock-in period ELSS 3 years",
    "riskometer": "riskometer risk level",
    "benchmark": "benchmark index",
    "statement": "capital gains statement account statement download",
}

_CACHE: dict[str, Any] = {}


def load_settings(path: Path = DEFAULT_SETTINGS) -> dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def load_chunks(path: Path = DEFAULT_CHUNKS) -> list[dict[str, Any]]:
    cache_key = f"chunks::{path}"
    if cache_key in _CACHE:
        return _CACHE[cache_key]
    if not path.exists():
        return []
    chunks: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                chunks.append(json.loads(line))
            except Exception:
                continue
    _CACHE[cache_key] = chunks
    return chunks


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9%]+", text.lower())


def _load_bm25(index_dir: Path, chunks: list[dict[str, Any]]):
    cache_key = f"bm25::{index_dir}"
    if cache_key in _CACHE:
        return _CACHE[cache_key]
    pkl = index_dir / "bm25.pkl"
    if pkl.exists():
        try:
            with pkl.open("rb") as f:
                obj = pickle.load(f)
            result = (obj.get("bm25"), obj.get("chunk_ids"))
            _CACHE[cache_key] = result
            return result
        except Exception:
            pass
    # Build in-memory
    try:
        from rank_bm25 import BM25Okapi  # type: ignore

        tokenized = [_tokenize(str(c.get("text", ""))) for c in chunks]
        bm25 = BM25Okapi(tokenized)
        result = (bm25, [c.get("chunk_id") for c in chunks])
        _CACHE[cache_key] = result
        return result
    except Exception:
        result = (None, None)
        _CACHE[cache_key] = result
        return result


def _load_embeddings(index_dir: Path):
    cache_key = f"emb::{index_dir}"
    if cache_key in _CACHE:
        return _CACHE[cache_key]
    emb_path = index_dir / "embeddings.npy"
    meta_path = index_dir / "embeddings_meta.json"
    if not emb_path.exists() or not meta_path.exists():
        result = (None, None, None)
        _CACHE[cache_key] = result
        return result
    try:
        import numpy as np  # type: ignore

        emb = np.load(emb_path)
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        result = (emb, meta.get("chunk_ids", []), meta.get("model"))
        _CACHE[cache_key] = result
        return result
    except Exception:
        result = (None, None, None)
        _CACHE[cache_key] = result
        return result


def _get_embedding_model(model_name: str):
    cache_key = f"model::{model_name}"
    if cache_key in _CACHE:
        return _CACHE[cache_key]
    try:
        from sentence_transformers import SentenceTransformer  # type: ignore

        model = SentenceTransformer(model_name)
        _CACHE[cache_key] = model
        return model
    except Exception:
        _CACHE[cache_key] = None
        return None


def _minmax_norm(scores: list[float]) -> list[float]:
    if not scores:
        return []
    lo, hi = min(scores), max(scores)
    if hi - lo < 1e-9:
        return [1.0 if s > 0 else 0.0 for s in scores]
    return [(s - lo) / (hi - lo) for s in scores]


def _keyword_overlap_score(query: str, text: str) -> float:
    q = set(_tokenize(query))
    t = set(_tokenize(text))
    if not q or not t:
        return 0.0
    return len(q & t) / math.sqrt(len(q) * len(t))


def filter_chunks(
    chunks: list[dict[str, Any]],
    scheme: Optional[str] = None,
    field: Optional[str] = None,
) -> list[dict[str, Any]]:
    out = []
    scheme_norm = (scheme or "").strip().lower()
    for c in chunks:
        c_scheme = str(c.get("scheme") or "").strip().lower()
        if scheme_norm:
            if c_scheme != scheme_norm and c_scheme != "general":
                continue
        out.append(c)

    prefs = FIELD_DOC_PREFS.get((field or "").strip().lower(), [])
    if prefs:
        pref_set = {p.lower() for p in prefs}

        def key(c: dict[str, Any]):
            dt = str(c.get("doc_type") or "").lower()
            return (0 if dt in pref_set else 1)

        out = sorted(out, key=key)
    return out


def _augment_query(query: str, field: str | None) -> str:
    hint = FIELD_QUERY_HINTS.get((field or "").strip().lower(), "")
    if not hint:
        return query
    # Avoid duplicating hints.
    ql = query.lower()
    extra = [w for w in hint.split() if w.lower() not in ql]
    if not extra:
        return query
    return query + " " + " ".join(extra)


def search(
    query: str,
    scheme: str | None = None,
    field: str | None = None,
    k: int = 5,
    pass_to_llm: int = 3,
    min_score: float | None = None,
    settings: dict[str, Any] | None = None,
    chunks: list[dict[str, Any]] | None = None,
    index_dir: Path = DEFAULT_INDEX_DIR,
) -> dict[str, Any]:
    """Hybrid search over ingested chunks."""
    if settings is None:
        settings = load_settings()
    retrieval_cfg = settings.get("retrieval", {}) or {}
    k = int(retrieval_cfg.get("k", k))
    pass_to_llm = int(retrieval_cfg.get("pass_to_llm", pass_to_llm))
    sem_w = float(retrieval_cfg.get("semantic_weight", 0.6))
    bm25_w = float(retrieval_cfg.get("bm25_weight", 0.4))
    if min_score is None:
        min_score = float(retrieval_cfg.get("min_score", 0.35))

    if chunks is None:
        chunks = load_chunks()
    if not chunks:
        return {"results": [], "top_for_llm": [], "best": None, "confidence": 0.0, "not_found_reason": "no_index"}

    filtered = filter_chunks(chunks, scheme=scheme, field=field)
    if not filtered:
        filtered = filter_chunks(chunks, scheme=None, field=field)
    if not filtered:
        filtered = chunks

    q_aug = _augment_query(query, field)

    # BM25 / lexical scores
    bm25, bm25_ids = _load_bm25(index_dir, chunks)
    bm25_scores = [0.0] * len(filtered)
    if bm25 is not None:
        qtok = _tokenize(q_aug)
        try:
            if bm25_ids and len(bm25_ids) == len(chunks):
                full_scores = bm25.get_scores(qtok)
                score_by_id = {cid: float(s) for cid, s in zip(bm25_ids, full_scores)}
                bm25_scores = [score_by_id.get(c.get("chunk_id"), 0.0) for c in filtered]
            else:
                bm25_scores = [_keyword_overlap_score(q_aug, str(c.get("text", ""))) for c in filtered]
        except Exception:
            bm25_scores = [_keyword_overlap_score(q_aug, str(c.get("text", ""))) for c in filtered]
    else:
        bm25_scores = [_keyword_overlap_score(q_aug, str(c.get("text", ""))) for c in filtered]

    # Semantic scores (optional)
    sem_scores = [0.0] * len(filtered)
    emb, emb_ids, model_name = _load_embeddings(index_dir)
    if emb is not None and emb_ids:
        try:
            model = _get_embedding_model(model_name or "sentence-transformers/all-MiniLM-L6-v2")
            if model is not None:
                id_to_row = {cid: i for i, cid in enumerate(emb_ids)}
                rows = []
                valid_idx = []
                for i, c in enumerate(filtered):
                    row = id_to_row.get(c.get("chunk_id"))
                    if row is not None and row < len(emb):
                        rows.append(row)
                        valid_idx.append(i)
                if rows:
                    q_emb = model.encode([q_aug], normalize_embeddings=True)[0]
                    mat = emb[rows]
                    sims = (mat @ q_emb).tolist()
                    for i, sim in zip(valid_idx, sims):
                        sem_scores[i] = float(sim)
        except Exception:
            sem_scores = [0.0] * len(filtered)

    bm25_n = _minmax_norm(bm25_scores)
    sem_n = _minmax_norm(sem_scores) if any(s != 0.0 for s in sem_scores) else [0.0] * len(filtered)

    if not any(s != 0.0 for s in sem_scores):
        sem_w_eff, bm25_w_eff = 0.0, 1.0
    else:
        sem_w_eff, bm25_w_eff = sem_w, bm25_w

    ranked: list[dict[str, Any]] = []
    for c, b, s, bn, sn in zip(filtered, bm25_scores, sem_scores, bm25_n, sem_n):
        score = (sem_w_eff * sn) + (bm25_w_eff * bn)
        # Small boost for preferred doc type match
        prefs = FIELD_DOC_PREFS.get((field or "").strip().lower(), [])
        if prefs and str(c.get("doc_type") or "").lower() in {p.lower() for p in prefs}:
            score += 0.03
        ranked.append({
            **c,
            "score": round(float(score), 6),
            "bm25_score": round(float(b), 6),
            "semantic_score": round(float(s), 6),
        })

    ranked.sort(key=lambda x: x.get("score", 0.0), reverse=True)
    results = ranked[:k]
    top_for_llm = ranked[:pass_to_llm]
    best = results[0] if results else None
    confidence = float(best.get("score", 0.0)) if best else 0.0

    not_found_reason = None
    if not best or confidence < float(min_score):
        not_found_reason = "low_confidence"

    return {
        "results": results,
        "top_for_llm": top_for_llm,
        "best": best,
        "confidence": confidence,
        "not_found_reason": not_found_reason,
        "query_used": q_aug,
    }


def format_citation(chunk: dict[str, Any]) -> dict[str, str]:
    doc_type = str(chunk.get("doc_type") or "source").replace("_", " ").title()
    scheme = str(chunk.get("scheme") or "GENERAL")
    label = f"{doc_type} · {scheme}" if scheme and scheme.upper() != "GENERAL" else doc_type
    return {
        "source_url": str(chunk.get("url") or ""),
        "source_label": label,
        "last_updated": str(chunk.get("doc_date") or chunk.get("fetched_on") or ""),
        "source_id": str(chunk.get("source_id") or ""),
        "section": str(chunk.get("section") or ""),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Smoke-test FactDesk retriever.")
    parser.add_argument("query", help="Query to search")
    parser.add_argument("--scheme", default=None, help="Scheme name filter")
    parser.add_argument("--field", default=None, help="Field hint (expense_ratio, exit_load, etc.)")
    parser.add_argument("-k", type=int, default=5)
    args = parser.parse_args(argv)

    res = search(args.query, scheme=args.scheme, field=args.field, k=args.k)
    print(json.dumps({
        "confidence": res["confidence"],
        "not_found_reason": res["not_found_reason"],
        "query_used": res.get("query_used"),
        "best_citation": format_citation(res["best"]) if res["best"] else None,
        "results": [
            {
                "chunk_id": r.get("chunk_id"),
                "score": r.get("score"),
                "scheme": r.get("scheme"),
                "doc_type": r.get("doc_type"),
                "section": r.get("section"),
                "url": r.get("url"),
                "text_preview": str(r.get("text", ""))[:180],
            }
            for r in res["results"]
        ],
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
