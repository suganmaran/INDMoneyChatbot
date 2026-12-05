"""Embedding utilities (Phase 3 - embeddings).

Builds and loads a local vector index for chunk retrieval.
Default model: sentence-transformers/all-MiniLM-L6-v2 (small, local).

Usage:
    python -m src.embeddings --build
    python -m src.embeddings --query "what is exit load"
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_CHUNKS = BASE_DIR / "data" / "processed" / "chunks.jsonl"
DEFAULT_INDEX_DIR = BASE_DIR / "data" / "index"
DEFAULT_MODEL = "sentence-transformers/all-MiniLM-L6-v2"


def load_chunks(path: Path = DEFAULT_CHUNKS) -> list[dict[str, Any]]:
    chunks: list[dict[str, Any]] = []
    if not path.exists():
        return chunks
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                chunks.append(json.loads(line))
            except Exception:
                continue
    return chunks


def _import_deps():
    try:
        import numpy as np  # type: ignore
    except Exception as e:
        raise RuntimeError("numpy is required for embeddings. Install with: pip install numpy") from e
    try:
        from sentence_transformers import SentenceTransformer  # type: ignore
    except Exception as e:
        raise RuntimeError(
            "sentence-transformers is required for embeddings. Install with: pip install sentence-transformers"
        ) from e
    return np, SentenceTransformer


def build_embeddings(
    chunks_path: Path = DEFAULT_CHUNKS,
    index_dir: Path = DEFAULT_INDEX_DIR,
    model_name: str = DEFAULT_MODEL,
    batch_size: int = 32,
) -> dict[str, Any]:
    """Embed chunks and persist embeddings + metadata to index_dir."""
    np, SentenceTransformer = _import_deps()
    chunks = load_chunks(chunks_path)
    if not chunks:
        raise RuntimeError(f"No chunks found at {chunks_path}. Run ingestion first.")

    texts = [str(c.get("text") or "") for c in chunks]
    ids = [str(c.get("chunk_id") or "") for c in chunks]

    print(f"[INFO] Loading embedding model: {model_name}")
    model = SentenceTransformer(model_name)
    print(f"[INFO] Encoding {len(texts)} chunks (batch_size={batch_size})...")
    vectors = model.encode(
        texts,
        batch_size=batch_size,
        show_progress_bar=True,
        normalize_embeddings=True,
        convert_to_numpy=True,
    )

    index_dir.mkdir(parents=True, exist_ok=True)
    emb_path = index_dir / "embeddings.npy"
    meta_path = index_dir / "embeddings_meta.json"
    np.save(emb_path, vectors)

    meta = {
        "model": model_name,
        "count": len(ids),
        "chunk_ids": ids,
        "dimensions": int(vectors.shape[1]) if hasattr(vectors, "shape") and len(vectors.shape) > 1 else None,
        "normalized": True,
        "source_chunks": str(chunks_path),
    }
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"[OK] Saved embeddings: {emb_path}")
    print(f"[OK] Saved metadata:   {meta_path}")
    return {"embeddings_path": str(emb_path), "meta_path": str(meta_path), **meta}


def load_embeddings_index(index_dir: Path = DEFAULT_INDEX_DIR):
    """Load (vectors, meta) or (None, None) if missing."""
    emb_path = index_dir / "embeddings.npy"
    meta_path = index_dir / "embeddings_meta.json"
    if not emb_path.exists() or not meta_path.exists():
        return None, None
    try:
        import numpy as np  # type: ignore
    except Exception:
        return None, None
    vectors = np.load(emb_path)
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    return vectors, meta


def embed_query(query: str, model_name: str = DEFAULT_MODEL):
    """Return a normalized embedding vector for a query."""
    np, SentenceTransformer = _import_deps()
    model = SentenceTransformer(model_name)
    return model.encode([query], normalize_embeddings=True, convert_to_numpy=True)[0]


def semantic_search(
    query: str,
    index_dir: Path = DEFAULT_INDEX_DIR,
    chunks: list[dict[str, Any]] | None = None,
    top_k: int = 5,
    model_name: str | None = None,
) -> list[dict[str, Any]]:
    """Search chunks by cosine similarity using local embeddings."""
    vectors, meta = load_embeddings_index(index_dir)
    if vectors is None or meta is None:
        return []
    if chunks is None:
        chunks = load_chunks()
    chunk_by_id = {str(c.get("chunk_id")): c for c in chunks}
    ids = meta.get("chunk_ids") or []
    model = model_name or meta.get("model") or DEFAULT_MODEL

    q = embed_query(query, model_name=model)
    # vectors are normalized, so dot product = cosine similarity
    scores = (vectors @ q)
    ranked_idx = scores.argsort()[::-1][:top_k]

    results: list[dict[str, Any]] = []
    for i in ranked_idx:
        i = int(i)
        cid = ids[i] if i < len(ids) else None
        chunk = chunk_by_id.get(cid, {})
        results.append({
            **chunk,
            "chunk_id": cid,
            "semantic_score": float(scores[i]),
            "score": float(scores[i]),
        })
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build/query local embedding index for FactDesk.")
    parser.add_argument("--build", action="store_true", help="Build embeddings from chunks.jsonl")
    parser.add_argument("--query", help="Run a semantic search query")
    parser.add_argument("--chunks", default=str(DEFAULT_CHUNKS), help="Path to chunks.jsonl")
    parser.add_argument("--index-dir", default=str(DEFAULT_INDEX_DIR), help="Index directory")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="Sentence-transformers model name")
    parser.add_argument("--top-k", type=int, default=5)
    args = parser.parse_args(argv)

    if args.build:
        build_embeddings(Path(args.chunks), Path(args.index_dir), args.model)
        return 0

    if args.query:
        results = semantic_search(args.query, Path(args.index_dir), load_chunks(Path(args.chunks)), args.top_k, args.model)
        if not results:
            print("No embedding index/results found. Build first with: python -m src.embeddings --build")
            return 1
        print(json.dumps([
            {
                "chunk_id": r.get("chunk_id"),
                "score": round(float(r.get("score", 0.0)), 6),
                "scheme": r.get("scheme"),
                "doc_type": r.get("doc_type"),
                "section": r.get("section"),
                "url": r.get("url"),
                "text_preview": str(r.get("text", ""))[:180],
            }
            for r in results
        ], indent=2, ensure_ascii=False))
        return 0

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
