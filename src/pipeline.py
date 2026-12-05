"""End-to-end query pipeline.

Phase 3 baseline (rule-based, no external LLM required):
PII shield -> router -> scheme resolver -> retriever -> generator -> validator.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from .generator import compose_refusal, generate_answer, not_found_answer
from .models import Answer
from .pii import block_message, detect_pii
from .router import classify
from .retriever import load_settings, search
from .scheme_resolver import load_schemes, resolve_scheme
from .validator import validate

BASE_DIR = Path(__file__).resolve().parent.parent
SETTINGS_PATH = BASE_DIR / "config" / "settings.yaml"
SCHEMES_PATH = BASE_DIR / "config" / "schemes.yaml"

REFUSE_INTENTS = {"ADVICE_REFUSE", "PERFORMANCE_REFUSE", "OUT_OF_SCOPE"}
SCHEME_REQUIRED_FIELDS = {"expense_ratio", "exit_load", "min_sip", "minimum_sip", "lock_in", "riskometer", "benchmark"}


def _load_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def _allowed_domains(settings: dict[str, Any]) -> list[str]:
    domains = settings.get("allowed_domains", []) or []
    return [str(d).strip() for d in domains if str(d).strip() and "TBD" not in str(d).upper()]


def answer_query(text: str) -> Answer:
    """Run the FactDesk pipeline for a user query."""
    raw = (text or "").strip()
    settings = load_settings(SETTINGS_PATH)
    app_cfg = settings.get("app", {}) or {}
    max_chars = int(app_cfg.get("max_query_chars", 300))

    if not raw:
        return Answer(text="Please enter a question.", kind="error")
    if len(raw) > max_chars:
        raw = raw[:max_chars]

    # 1) PII shield (before logging/routing/LLM)
    pii = detect_pii(raw)
    if pii.matched:
        return Answer(text=block_message(), kind="block")

    # 2) Intent router
    route = classify(raw)

    # 3) Refusals
    if route.intent in REFUSE_INTENTS:
        ans = compose_refusal(route.intent, raw)
        # Validator check for domain/safety (no passages needed)
        vr = validate(ans, passages=[], allowed_domains=_allowed_domains(settings))
        if not vr.ok:
            # Safe fallback refusal
            return compose_refusal("OUT_OF_SCOPE", raw)
        return ans

    # 4) Scheme resolution
    schemes = load_schemes(SCHEMES_PATH)
    scheme = route.scheme or resolve_scheme(raw, schemes)
    if scheme is None and (route.field in SCHEME_REQUIRED_FIELDS) and len(schemes) > 0:
        # Only ask for clarification when the corpus is scheme-specific.
        # With current GENERAL-only starter corpus, we can still answer generally.
        has_scheme_specific = False
        try:
            from .retriever import load_chunks

            has_scheme_specific = any(str(c.get("scheme", "")).upper() not in {"", "GENERAL"} for c in load_chunks())
        except Exception:
            has_scheme_specific = False
        if has_scheme_specific:
            return Answer(
                text="Which scheme is this question about? Please choose one of the supported schemes.",
                kind="clarify",
                chips=[str(s.get("name")) for s in schemes if s.get("name")],
            )

    # 5) Retrieval
    res = search(raw, scheme=scheme, field=route.field, settings=settings)
    top_for_llm = res.get("top_for_llm") or []
    best = res.get("best")
    if not top_for_llm or res.get("not_found_reason") == "low_confidence":
        closest_url = str((best or {}).get("url") or "https://www.amfiindia.com/investor")
        closest_label = "Official source"
        if best:
            doc_type = str(best.get("doc_type") or "source").replace("_", " ").title()
            closest_label = f"{doc_type} (closest match)"
        return not_found_answer(closest_url=closest_url, closest_label=closest_label)

    # 6) Grounded generation
    draft = generate_answer(raw, top_for_llm)
    vr = validate(draft, passages=top_for_llm, allowed_domains=_allowed_domains(settings))
    if not vr.ok:
        # One simple retry: regenerate from only the best passage.
        draft2 = generate_answer(raw, top_for_llm[:1])
        vr2 = validate(draft2, passages=top_for_llm[:1], allowed_domains=_allowed_domains(settings))
        if not vr2.ok:
            closest_url = str((best or {}).get("url") or "https://www.amfiindia.com/investor")
            return not_found_answer(closest_url=closest_url, closest_label="Official source")
        draft = draft2

    # Ensure citation metadata present (deterministic from best chunk)
    if best and not draft.source_url:
        draft.source_url = str(best.get("url") or "")
    if best and not draft.last_updated:
        draft.last_updated = str(best.get("doc_date") or best.get("fetched_on") or "")
    if best and not draft.source_label:
        doc_type = str(best.get("doc_type") or "source").replace("_", " ").title()
        scheme_name = str(best.get("scheme") or "GENERAL")
        draft.source_label = f"{doc_type} · {scheme_name}" if scheme_name.upper() != "GENERAL" else doc_type
    if best and not draft.doc_type:
        draft.doc_type = str(best.get("doc_type") or "")

    return draft
