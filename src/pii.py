"""PII shield.

Runs before any logging/routing/LLM call. If any pattern matches, the caller
should block the request and discard the raw text.
"""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass
class PiiMatch:
    matched: bool
    kind: str | None = None


# Patterns are intentionally conservative but catch common PII formats.
_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("pan", re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b", re.IGNORECASE)),
    ("aadhaar", re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b")),
    ("phone", re.compile(r"\b(?:\+?91[\s-]?)?[6-9]\d{9}\b")),
    ("email", re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b", re.IGNORECASE)),
    ("otp", re.compile(r"(?i)\b(?:otp|one[-\s]?time\s?password)\b[^\d]{0,10}\b\d{4,8}\b|\b\d{4,8}\b[^\d]{0,10}\b(?:otp|one[-\s]?time\s?password)\b")),
    # Account/folio-like numbers (9-18 digits). Keep last to reduce noisy kind labels.
    ("account_number", re.compile(r"\b\d{9,18}\b")),
]


def detect_pii(text: str) -> PiiMatch:
    """Return whether text contains PII."""
    if not text:
        return PiiMatch(matched=False, kind=None)

    # Ignore very short numeric tokens in normal questions by checking contextually
    # for account_number only when no other PII matched; pattern already requires 9+ digits.
    for kind, pattern in _PATTERNS:
        if pattern.search(text):
            return PiiMatch(matched=True, kind=kind)
    return PiiMatch(matched=False, kind=None)


def block_message() -> str:
    return "Please don't share personal or account details. I only need your question about the scheme."
