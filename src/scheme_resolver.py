"""Scheme resolver (Phase 2).

Resolves scheme mentions from user text using config/schemes.yaml aliases/names.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Optional

import yaml

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_SCHEMES_PATH = BASE_DIR / "config" / "schemes.yaml"


def load_schemes(path: Path = DEFAULT_SCHEMES_PATH) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    schemes = data.get("schemes", []) or []
    # Normalize
    out = []
    for s in schemes:
        if not isinstance(s, dict):
            continue
        if s.get("enabled", True) is False:
            continue
        out.append(s)
    return out


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower().strip())


def resolve_scheme(text: str, known_schemes: list[dict[str, Any]] | None = None) -> Optional[str]:
    """Return canonical scheme name if detected, else None.

    Matching strategy:
    - exact/alias substring match (normalized)
    - prefers longer alias matches to avoid generic collisions
    """
    if known_schemes is None:
        known_schemes = load_schemes()
    q = _normalize(text)
    if not q:
        return None

    best: tuple[int, str] | None = None  # (match_len, scheme_name)
    for scheme in known_schemes:
        name = str(scheme.get("name") or "").strip()
        if not name:
            continue
        candidates = [name] + [str(a) for a in (scheme.get("aliases") or []) if str(a).strip()]
        for cand in candidates:
            c = _normalize(cand)
            if not c or len(c) < 3:
                continue
            # word-boundary-ish substring match
            pattern = r"(?<![a-z0-9])" + re.escape(c) + r"(?![a-z0-9])"
            if re.search(pattern, q):
                score = len(c)
                if best is None or score > best[0]:
                    best = (score, name)
    return best[1] if best else None


def resolve_scheme_id(text: str, known_schemes: list[dict[str, Any]] | None = None) -> Optional[str]:
    """Return scheme id if detected, else None."""
    if known_schemes is None:
        known_schemes = load_schemes()
    name = resolve_scheme(text, known_schemes)
    if not name:
        return None
    for s in known_schemes:
        if str(s.get("name") or "").strip() == name:
            return str(s.get("id") or name)
    return name
