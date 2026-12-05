"""Corpus ingestion pipeline (Phase 1).

Reads data/sources.csv, fetches/parses sources, chunks text, and builds indexes.

Usage:
    python -m src.ingest
    python -m src.ingest --sources data/sources.csv --no-embeddings
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import pickle
import re
import sys
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import urlparse

import yaml

# Optional deps are imported lazily inside functions to keep the skeleton light.

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_SOURCES = BASE_DIR / "data" / "sources.csv"
DEFAULT_RAW_DIR = BASE_DIR / "data" / "raw"
DEFAULT_PROCESSED = BASE_DIR / "data" / "processed" / "chunks.jsonl"
DEFAULT_INDEX_DIR = BASE_DIR / "data" / "index"
DEFAULT_SETTINGS = BASE_DIR / "config" / "settings.yaml"


def load_settings(path: Path = DEFAULT_SETTINGS) -> dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def allowed_domains(settings: dict[str, Any]) -> set[str]:
    domains = settings.get("allowed_domains", []) or []
    return {str(d).lower().strip() for d in domains if str(d).strip() and "TBD" not in str(d).upper()}


def is_allowlisted(url: str, domains: set[str]) -> bool:
    try:
        host = (urlparse(url).hostname or "").lower().strip()
    except Exception:
        return False
    if not host:
        return False
    # Allow exact domain or subdomain match.
    for d in domains:
        d = d.lower().strip()
        if host == d or host.endswith("." + d):
            return True
    return False


def read_sources_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        raise FileNotFoundError(f"sources.csv not found: {path}")
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        rows: list[dict[str, str]] = []
        for row in reader:
            # Normalize keys/values
            clean = {str(k).strip(): (str(v).strip() if v is not None else "") for k, v in row.items()}
            # Skip fully empty rows
            if not any(clean.values()):
                continue
            rows.append(clean)
        return rows


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", errors="ignore")).hexdigest()


def safe_filename(name: str) -> str:
    name = re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip("._")
    return name[:180] or "source"


def fetch_url(url: str, timeout: int = 30) -> tuple[bytes, str]:
    import requests  # type: ignore

    headers = {
        "User-Agent": "FactDeskIngest/1.0 (+https://indmoney.com; educational prototype)",
        "Accept": "text/html,application/xhtml+xml,application/pdf;q=0.9,*/*;q=0.8",
    }
    resp = requests.get(url, headers=headers, timeout=timeout)
    resp.raise_for_status()
    content_type = resp.headers.get("content-type", "").lower()
    return resp.content, content_type


def html_to_text_and_sections(content: bytes) -> list[dict[str, Any]]:
    from bs4 import BeautifulSoup  # type: ignore

    soup = BeautifulSoup(content, "html.parser")
    for tag in soup(["script", "style", "noscript", "svg", "header", "footer", "nav", "form", "aside"]):
        tag.decompose()

    # Prefer main/article content when available.
    root = soup.find("main") or soup.find("article") or soup.body or soup

    sections: list[dict[str, Any]] = []
    current_section = "Introduction"
    current_lines: list[str] = []

    def flush() -> None:
        nonlocal current_lines
        text = "\n".join([ln.strip() for ln in current_lines if ln.strip()]).strip()
        if text:
            sections.append({"section": current_section, "page": None, "text": text})
        current_lines = []

    # Walk relevant elements in order.
    for el in root.find_all(["h1", "h2", "h3", "h4", "h5", "h6", "p", "li", "td", "th", "tr", "caption", "pre"]):
        name = (el.name or "").lower()
        text = " ".join(el.get_text(" ", strip=True).split())
        if not text:
            continue
        if name in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            flush()
            current_section = text[:120]
            continue
        # For table rows, keep compact row text.
        if name == "tr":
            # Avoid duplicating when td/th already captured individually in some pages.
            # Only add if it has multiple cells worth joining.
            cells = [" ".join(c.get_text(" ", strip=True).split()) for c in el.find_all(["td", "th"], recursive=False)]
            cells = [c for c in cells if c]
            if len(cells) >= 2:
                current_lines.append(" | ".join(cells))
            continue
        current_lines.append(text)

    flush()

    # Fallback: whole page text if structured parse yielded too little.
    if sum(len(s["text"]) for s in sections) < 200:
        text = " ".join(root.get_text(" ", strip=True).split())
        if text:
            sections = [{"section": "Page", "page": None, "text": text}]
    return sections


def pdf_to_text_and_sections(content: bytes) -> list[dict[str, Any]]:
    # Try pdfplumber first.
    try:
        import pdfplumber  # type: ignore

        sections: list[dict[str, Any]] = []
        from io import BytesIO

        with pdfplumber.open(BytesIO(content)) as pdf:
            for i, page in enumerate(pdf.pages, start=1):
                text = page.extract_text() or ""
                text = "\n".join(line.strip() for line in text.splitlines() if line.strip()).strip()
                if text:
                    sections.append({"section": f"Page {i}", "page": i, "text": text})
        if sections:
            return sections
    except Exception:
        pass

    # Fallback: pypdf
    try:
        from pypdf import PdfReader  # type: ignore
        from io import BytesIO

        reader = PdfReader(BytesIO(content))
        sections = []
        for i, page in enumerate(reader.pages, start=1):
            text = page.extract_text() or ""
            text = "\n".join(line.strip() for line in text.splitlines() if line.strip()).strip()
            if text:
                sections.append({"section": f"Page {i}", "page": i, "text": text})
        return sections
    except Exception as e:
        raise RuntimeError(f"PDF parsing failed (install pdfplumber or pypdf): {e}") from e


def extract_doc_date(text: str, fallback: str) -> str:
    """Try to extract a document date from text; return ISO date or fallback."""
    if not text:
        return fallback
    # Common patterns: "as on 30 Nov 2025", "As of November 30, 2025", "31/12/2025"
    patterns = [
        r"(?i)\b(?:as\s+on|as\s+of|dated?)\s*[:\-]?\s*(\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4})",
        r"(?i)\b(?:as\s+on|as\s+of|dated?)\s*[:\-]?\s*([A-Za-z]{3,9}\s+\d{1,2},?\s+\d{4})",
        r"(?i)\b(?:as\s+on|as\s+of|dated?)\s*[:\-]?\s*(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})",
    ]
    for pat in patterns:
        m = re.search(pat, text)
        if m:
            raw = m.group(1).strip().replace(",", "")
            for fmt in ("%d %b %Y", "%d %B %Y", "%B %d %Y", "%b %d %Y", "%d/%m/%Y", "%d-%m-%Y", "%d/%m/%y", "%d-%m-%y"):
                try:
                    return datetime.strptime(raw, fmt).date().isoformat()
                except Exception:
                    continue
    return fallback


def chunk_text(text: str, max_chars: int = 1400, overlap_chars: int = 200) -> list[str]:
    """Simple char-based chunker (approx 200-350 tokens) with overlap."""
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return []
    if len(text) <= max_chars:
        return [text]
    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(len(text), start + max_chars)
        # Try to break at sentence boundary.
        if end < len(text):
            window = text[start:end]
            cut = max(window.rfind(". "), window.rfind("? "), window.rfind("! "), window.rfind("; "))
            if cut > int(max_chars * 0.6):
                end = start + cut + 1
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= len(text):
            break
        start = max(0, end - overlap_chars)
    return chunks


def build_chunks_for_source(
    source: dict[str, str],
    sections: list[dict[str, Any]],
    fetched_on: str,
) -> list[dict[str, Any]]:
    source_id = source.get("id") or "S?"
    scheme = source.get("scheme") or "GENERAL"
    doc_type = source.get("doc_type") or "unknown"
    url = source.get("url") or ""
    # Use extracted doc_date if available, else from CSV, else fetched_on.
    full_text = " ".join(s.get("text", "") for s in sections[:3])
    doc_date = extract_doc_date(full_text, source.get("doc_date") or fetched_on)

    chunks: list[dict[str, Any]] = []
    idx = 0
    for sec in sections:
        sec_name = str(sec.get("section") or "Section").strip()[:120]
        page = sec.get("page")
        sec_text = str(sec.get("text") or "").strip()
        if not sec_text:
            continue
        # Prefix for embedding/context as per plan.
        prefixed = f"[{scheme} | {doc_type} | {sec_name}] {sec_text}"
        for part in chunk_text(prefixed):
            idx += 1
            chunks.append(
                {
                    "chunk_id": f"{source_id}_{idx:03d}",
                    "source_id": source_id,
                    "url": url,
                    "doc_type": doc_type,
                    "scheme": scheme,
                    "section": sec_name,
                    "page": page,
                    "doc_date": doc_date,
                    "fetched_on": fetched_on,
                    "text": part,
                }
            )
    return chunks


def save_raw(content: bytes, raw_dir: Path, source: dict[str, str], content_type: str, url: str) -> Path:
    raw_dir.mkdir(parents=True, exist_ok=True)
    sid = safe_filename(source.get("id") or "source")
    # Guess extension.
    url_lower = url.lower()
    if "pdf" in content_type or url_lower.endswith(".pdf"):
        ext = ".pdf"
    elif "html" in content_type or url_lower.endswith(".html") or url_lower.endswith(".htm") or not Path(url_lower).suffix:
        ext = ".html"
    else:
        ext = Path(urlparse(url_lower).path).suffix or ".bin"
    path = raw_dir / f"{sid}{ext}"
    path.write_bytes(content)
    return path


def parse_source(content: bytes, content_type: str, url: str) -> list[dict[str, Any]]:
    url_lower = url.lower()
    if "pdf" in content_type or url_lower.endswith(".pdf"):
        return pdf_to_text_and_sections(content)
    return html_to_text_and_sections(content)


def build_bm25_index(chunks: list[dict[str, Any]], index_dir: Path) -> Path | None:
    try:
        from rank_bm25 import BM25Okapi  # type: ignore
    except Exception as e:
        print(f"[WARN] rank_bm25 not installed; skipping BM25 index ({e})")
        return None

    corpus = [str(c.get("text", "")) for c in chunks]
    tokenized = [re.findall(r"[a-z0-9%]+", doc.lower()) for doc in corpus]
    bm25 = BM25Okapi(tokenized)
    index_dir.mkdir(parents=True, exist_ok=True)
    path = index_dir / "bm25.pkl"
    with path.open("wb") as f:
        pickle.dump({"bm25": bm25, "tokenized": tokenized, "chunk_ids": [c["chunk_id"] for c in chunks]}, f)
    return path


def build_embeddings_index(chunks: list[dict[str, Any]], index_dir: Path, model_name: str) -> Path | None:
    """Build a simple local embedding index (numpy + json metadata).

    Uses sentence-transformers if available. This keeps Phase 1 runnable without Chroma.
    """
    try:
        from sentence_transformers import SentenceTransformer  # type: ignore
        import numpy as np  # type: ignore
    except Exception as e:
        print(f"[WARN] Embeddings deps not installed; skipping vector index ({e})")
        return None

    texts = [str(c.get("text", "")) for c in chunks]
    print(f"[INFO] Loading embedding model: {model_name}")
    model = SentenceTransformer(model_name)
    embeddings = model.encode(texts, show_progress_bar=True, normalize_embeddings=True)
    index_dir.mkdir(parents=True, exist_ok=True)
    emb_path = index_dir / "embeddings.npy"
    meta_path = index_dir / "embeddings_meta.json"
    import numpy as np  # type: ignore

    np.save(emb_path, embeddings)
    meta = {
        "model": model_name,
        "count": len(chunks),
        "chunk_ids": [c["chunk_id"] for c in chunks],
    }
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return emb_path

def write_chunks_jsonl(chunks: list[dict[str, Any]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for c in chunks:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")


def update_sources_csv(path: Path, rows: list[dict[str, str]]) -> None:
    if not rows:
        return
    fieldnames = ["id", "url", "publisher", "doc_type", "scheme", "title", "fetched_on", "doc_date", "checksum"]
    # Preserve any extra columns.
    for r in rows:
        for k in r.keys():
            if k not in fieldnames:
                fieldnames.append(k)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for r in rows:
            writer.writerow({k: r.get(k, "") for k in fieldnames})


def print_report(rows: list[dict[str, str]], chunks: list[dict[str, Any]], failures: list[dict[str, str]]) -> None:
    print("\n=== Ingestion Report ===")
    print(f"Sources processed: {len(rows)}")
    print(f"Chunks created:    {len(chunks)}")
    print(f"Failures:          {len(failures)}")
    by_source: dict[str, int] = {}
    for c in chunks:
        by_source[c["source_id"]] = by_source.get(c["source_id"], 0) + 1
    for r in rows:
        sid = r.get("id", "?")
        count = by_source.get(sid, 0)
        flag = "  [WARN <3 chunks]" if count < 3 else ""
        print(f" - {sid}: {count} chunks | {r.get('doc_type','')} | {r.get('scheme','')}{flag}")
    if failures:
        print("\nFailures:")
        for fail in failures:
            print(f" - {fail.get('id','?')} {fail.get('url','')}: {fail.get('error','')}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Ingest FactDesk sources and build indexes.")
    parser.add_argument("--sources", default=str(DEFAULT_SOURCES), help="Path to sources.csv")
    parser.add_argument("--settings", default=str(DEFAULT_SETTINGS), help="Path to settings.yaml")
    parser.add_argument("--raw-dir", default=str(DEFAULT_RAW_DIR), help="Directory for raw snapshots")
    parser.add_argument("--out", default=str(DEFAULT_PROCESSED), help="Output chunks.jsonl path")
    parser.add_argument("--index-dir", default=str(DEFAULT_INDEX_DIR), help="Index output directory")
    parser.add_argument("--no-embeddings", action="store_true", help="Skip embedding/vector index build")
    parser.add_argument("--embedding-model", default="sentence-transformers/all-MiniLM-L6-v2", help="Embedding model name")
    parser.add_argument("--timeout", type=int, default=30, help="Fetch timeout seconds")
    args = parser.parse_args(argv)

    sources_path = Path(args.sources)
    settings = load_settings(Path(args.settings))
    domains = allowed_domains(settings)
    if not domains:
        print("[WARN] No allowed domains configured (or only TBD). Falling back to AMC/SEBI/AMFI defaults.")
        domains = {"amfiindia.com", "sebi.gov.in"}

    rows = read_sources_csv(sources_path)
    if not rows:
        print("[ERROR] No sources found in sources.csv. Add 15-25 allow-listed URLs first.")
        return 1

    all_chunks: list[dict[str, Any]] = []
    failures: list[dict[str, str]] = []
    fetched_on = datetime.now(timezone.utc).date().isoformat()

    for row in rows:
        sid = row.get("id") or "(missing-id)"
        url = row.get("url") or ""
        if not url:
            failures.append({"id": sid, "url": url, "error": "missing url"})
            continue
        if not is_allowlisted(url, domains):
            failures.append({"id": sid, "url": url, "error": f"domain not allow-listed (allowed: {sorted(domains)})"})
            continue
        try:
            print(f"[INFO] Fetching {sid}: {url}")
            content, content_type = fetch_url(url, timeout=args.timeout)
            raw_path = save_raw(content, Path(args.raw_dir), row, content_type, url)
            sections = parse_source(content, content_type, url)
            if not sections:
                raise RuntimeError("no text extracted")
            full_text = "\n".join(s.get("text", "") for s in sections)
            row["fetched_on"] = row.get("fetched_on") or fetched_on
            row["doc_date"] = extract_doc_date(full_text, row.get("doc_date") or row["fetched_on"])
            row["checksum"] = sha256_text(full_text)
            chunks = build_chunks_for_source(row, sections, fetched_on=row["fetched_on"])
            if not chunks:
                raise RuntimeError("no chunks produced")
            all_chunks.extend(chunks)
            print(f"[OK]   {sid}: {len(chunks)} chunks -> {raw_path.name}")
        except Exception as e:
            failures.append({"id": sid, "url": url, "error": str(e)})
            print(f"[FAIL] {sid}: {e}")

    if not all_chunks:
        print("[ERROR] No chunks produced. Fix source URLs/parsing and retry.")
        print_report(rows, all_chunks, failures)
        return 1

    write_chunks_jsonl(all_chunks, Path(args.out))
    print(f"[INFO] Wrote chunks: {args.out} ({len(all_chunks)} chunks)")

    bm25_path = build_bm25_index(all_chunks, Path(args.index_dir))
    if bm25_path:
        print(f"[INFO] Wrote BM25 index: {bm25_path}")

    if not args.no_embeddings:
        emb_path = build_embeddings_index(all_chunks, Path(args.index_dir), args.embedding_model)
        if emb_path:
            print(f"[INFO] Wrote embeddings: {emb_path}")
    else:
        print("[INFO] Skipping embeddings (--no-embeddings)")

    # Persist updated fetched_on/doc_date/checksum back to CSV.
    update_sources_csv(sources_path, rows)
    print(f"[INFO] Updated sources metadata: {sources_path}")

    print_report(rows, all_chunks, failures)

    # Exit non-zero if there were failures (so CI/user notices).
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
