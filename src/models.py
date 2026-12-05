"""Core data contracts for the FactDesk pipeline."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal, Optional


Intent = Literal[
    "FACT_LOOKUP",
    "PROCESS_HOWTO",
    "GLOSSARY",
    "ADVICE_REFUSE",
    "PERFORMANCE_REFUSE",
    "PII_BLOCK",
    "OUT_OF_SCOPE",
]

AnswerKind = Literal["answer", "refusal", "clarify", "block", "not_found", "error"]


@dataclass
class RouterResult:
    intent: Intent
    field: Optional[str] = None  # expense_ratio, exit_load, min_sip, lock_in, riskometer, benchmark, statement, other
    scheme: Optional[str] = None
    confidence: float = 0.0


@dataclass
class Answer:
    text: str
    source_url: str = ""
    source_label: str = ""
    last_updated: str = ""
    evidence: Optional[str] = None
    kind: AnswerKind = "answer"
    chips: Optional[list[str]] = field(default=None)
    doc_type: str = ""


@dataclass
class SourceRecord:
    id: str
    url: str
    publisher: str  # AMC | AMFI | SEBI
    doc_type: str   # scheme_page, factsheet, kim, sid, faq, riskometer_note, statement_guide, edu
    scheme: str     # scheme name or GENERAL
    title: str
    fetched_on: str
    doc_date: str = ""
    checksum: str = ""


@dataclass
class Chunk:
    chunk_id: str
    source_id: str
    url: str
    doc_type: str
    scheme: str
    section: str
    page: Optional[int]
    doc_date: str
    fetched_on: str
    text: str
