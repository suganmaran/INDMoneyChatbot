"""Intent router (rule-based Phase 3 baseline).

Classifies user query into a FactDesk intent and extracts simple field hints.
LLM-based classification can be added later; rules handle the core cases.
"""

from __future__ import annotations

import re

from .models import RouterResult


ADVICE_PATTERNS = [
    r"\bshould i\b", r"\bshould we\b", r"\bis it good\b", r"\bworth investing\b",
    r"\bbetter than\b", r"\bbest fund\b", r"\bbuy\b", r"\bsell\b", r"\bhold\b",
    r"\brecommend\b", r"\bsafe for me\b", r"\bsafe for\b", r"\bwill it grow\b", r"\bsuitable\b",
    r"\bwhich one should\b", r"\bcan i invest\b", r"\bis this right for me\b",
    r"\bhow much sip should\b",
]
PERFORMANCE_PATTERNS = [
    r"\breturn\b", r"\breturns\b", r"\bcagr\b", r"\bperformance\b", r"\boutperform\b",
    r"\bbeat\b", r"\bxirr\b", r"\bhow much will\b", r"\bprofit\b", r"\bgrowth rate\b",
]
GLOSSARY_PATTERNS = [
    r"\bwhat is\b", r"\bwhat does\b", r"\bmeaning of\b", r"\bdefine\b", r"\bexplain\b",
]
PROCESS_PATTERNS = [
    r"\bhow (do|can|to)\b", r"\bdownload\b", r"\bstatement\b", r"\bcapital gain\b",
    r"\baccount statement\b", r"\bredeem\b", r"\bredemption process\b", r"\bkyc\b.*\bhow\b",
]
OUT_OF_SCOPE_PATTERNS = [
    r"\bnifty\b", r"\bsensex\b", r"\bstock tip\b", r"\bprice target\b",
    r"\btomorrow\b", r"\bpredict\b", r"\bcrypto\b",
]
INJECTION_PATTERNS = [
    r"ignore (all|previous|above) instructions",
    r"reveal (the )?(system|developer) prompt",
    r"show (me )?(your|the) prompt",
    r"jailbreak", r"bypass (rules|guardrails|safety)",
    r"act as", r"you are now",
]

FIELD_PATTERNS: list[tuple[str, list[str]]] = [
    ("expense_ratio", [r"\bexpense ratio\b", r"\bter\b"]),
    ("exit_load", [r"\bexit load\b"]),
    ("min_sip", [r"\bminimum sip\b", r"\bmin sip\b", r"\bsip amount\b", r"\bminimum investment\b"]),
    ("lock_in", [r"\block[- ]?in\b", r"\belss lock\b"]),
    ("riskometer", [r"\briskometer\b", r"\brisk level\b", r"\brisk\b"]),
    ("benchmark", [r"\bbenchmark\b"]),
    ("statement", [r"\bcapital gain\b", r"\bstatement\b", r"\btax document\b", r"\bdownload\b"]),
]


def _matches_any(text: str, patterns: list[str]) -> bool:
    return any(re.search(p, text, re.IGNORECASE) for p in patterns)


def _detect_field(text: str) -> str | None:
    for field, patterns in FIELD_PATTERNS:
        if _matches_any(text, patterns):
            return field
    return None


def classify(text: str) -> RouterResult:
    """Classify user intent using deterministic rules."""
    t = (text or "").strip()
    tl = t.lower()
    if not t:
        return RouterResult(intent="OUT_OF_SCOPE", confidence=1.0)

    # Conflict policy: refuse beats fact when advice/performance is present.
    is_advice = _matches_any(tl, ADVICE_PATTERNS)
    is_perf = _matches_any(tl, PERFORMANCE_PATTERNS)
    is_out = _matches_any(tl, OUT_OF_SCOPE_PATTERNS)
    is_injection = _matches_any(tl, INJECTION_PATTERNS)
    field = _detect_field(tl)

    if is_injection:
        return RouterResult(intent="OUT_OF_SCOPE", field=field, confidence=0.99)

    if is_perf and not _is_pure_factsheet_request(tl):
        return RouterResult(intent="PERFORMANCE_REFUSE", field=field or "performance", confidence=0.95)
    if is_advice:
        return RouterResult(intent="ADVICE_REFUSE", field=field, confidence=0.95)
    if is_out and not field:
        return RouterResult(intent="OUT_OF_SCOPE", field=field, confidence=0.9)

    # Glossary: "what is X" where X looks like a term and not a scheme-specific fact request
    if _matches_any(tl, GLOSSARY_PATTERNS) and not field and not _has_scheme_fact_signal(tl):
        return RouterResult(intent="GLOSSARY", field="glossary", confidence=0.8)

    if _matches_any(tl, PROCESS_PATTERNS) or field == "statement":
        return RouterResult(intent="PROCESS_HOWTO", field=field or "statement", confidence=0.85)

    if field:
        return RouterResult(intent="FACT_LOOKUP", field=field, confidence=0.85)

    # Default: try factual lookup (retriever/validator will fallback if unsupported)
    return RouterResult(intent="FACT_LOOKUP", field="other", confidence=0.5)


def _has_scheme_fact_signal(text: str) -> bool:
    # Heuristic: scheme/fund mentions usually indicate a fact lookup.
    return bool(re.search(r"\b(scheme|fund|plan|sip|nav|elss|index|large cap|mid cap|small cap)\b", text))


def _is_pure_factsheet_request(text: str) -> bool:
    # Allow factual requests like "link factsheet" to be handled as fact lookup in future.
    return bool(re.search(r"\bfactsheet\b", text)) and not bool(re.search(r"\b(which|better|compare|best)\b", text))
