"""Answer validator / guardrails (Phase 3 baseline)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import urlparse

from .models import Answer


@dataclass
class ValidationResult:
    ok: bool
    issues: list[str]


ADVICE_WORDS = [
    "you should", "i recommend", "recommend", "good choice", "best", "safe for you",
    "buy", "sell", "hold", "worth investing",
]
PERF_WORDS = ["outperform", "beat", "guaranteed return", "will give returns"]


def _sentence_count(text: str) -> int:
    parts = [p.strip() for p in re.split(r"(?<=[.!?])\s+", (text or "").strip()) if p.strip()]
    return len(parts)


def _domain_ok(url: str, allowed_domains: list[str]) -> bool:
    if not url:
        return False
    host = (urlparse(url).hostname or "").lower()
    for d in allowed_domains:
        d = d.lower().strip()
        if host == d or host.endswith("." + d):
            return True
    return False


def _numbers_in_passages(answer_text: str, passages: list[dict]) -> bool:
    # Ignore years and common small integers that may appear in boilerplate.
    nums = re.findall(r"\b\d+(?:\.\d+)?%?\b", answer_text or "")
    if not nums:
        return True
    passage_text = " ".join(str(p.get("text") or "") for p in passages)
    for n in nums:
        # Skip years like 2024/2025/2026
        if re.fullmatch(r"20\d{2}", n):
            continue
        if n not in passage_text:
            return False
    return True


def validate(answer: Answer, passages: list[dict], allowed_domains: list[str]) -> ValidationResult:
    issues: list[str] = []
    text = (answer.text or "").strip()

    # V1 sentence count
    if _sentence_count(text) > 3:
        issues.append("V1: answer exceeds 3 sentences")

    # V2 exactly one link (we enforce by model having single source_url; empty allowed only for block/error)
    if answer.kind in {"answer", "refusal", "not_found"}:
        if not answer.source_url:
            if answer.kind != "block":
                issues.append("V2: missing source_url")
        # model only supports one URL field, so "multiple links" can't be represented; also check text for URLs
        urls_in_text = re.findall(r"https?://\S+", text)
        if len(urls_in_text) > 0:
            issues.append("V2: URL should not appear in answer text")

    # V3 domain allow-list
    if answer.source_url:
        if allowed_domains and not _domain_ok(answer.source_url, allowed_domains):
            issues.append("V3: source domain not allow-listed")

    # V4 number grounding (only for answers)
    if answer.kind == "answer" and not _numbers_in_passages(text, passages):
        issues.append("V4: answer contains number not found in passages")

    # V5 advice language
    low = text.lower()
    if answer.kind == "answer" and any(w in low for w in ADVICE_WORDS):
        issues.append("V5: advice language detected")

    # V6 performance language
    if answer.kind == "answer" and any(w in low for w in PERF_WORDS):
        issues.append("V6: performance language detected")

    # V7 PII echo (basic)
    pii_patterns = [r"\b[A-Z]{5}[0-9]{4}[A-Z]\b", r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b", r"\b(?:\+?91[\s-]?)?[6-9]\d{9}\b"]
    if any(re.search(p, text, re.IGNORECASE) for p in pii_patterns):
        issues.append("V7: possible PII in output")

    # V8 freshness / last_updated presence (warn-level for answers; not hard fail for MVP)
    if answer.kind == "answer" and not answer.last_updated:
        issues.append("V8: missing last_updated")

    # V9 evidence exists in passage (if provided)
    if answer.evidence and passages:
        ev = answer.evidence.strip().lower()
        passage_text = " ".join(str(p.get("text") or "").lower() for p in passages)
        if ev and ev not in passage_text:
            # soft issue; don't hard fail
            pass

    # Decide hard-fail rules for MVP
    hard_prefixes = ("V1", "V2", "V3", "V4", "V5", "V6", "V7")
    hard = [i for i in issues if i.startswith(hard_prefixes)]
    return ValidationResult(ok=len(hard) == 0, issues=issues)
