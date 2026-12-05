"""Answer/refusal generator (Phase 7 - Answer).

Grounded, extractive baseline (no external LLM required).
Can be extended to use an LLM with prompts/answer.txt when configured.
"""

from __future__ import annotations

import re
from typing import Any

from .models import Answer


def _clean_text(text: str) -> str:
    text = re.sub(r"^\[[^\]]+\]\s*", "", (text or "").strip())
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _split_sentences(text: str) -> list[str]:
    text = _clean_text(text)
    if not text:
        return []
    parts = re.split(r"(?<=[.!?])\s+", text)
    return [p.strip() for p in parts if p.strip()]


def _best_sentences(text: str, question: str = "", max_sentences: int = 2) -> str:
    """Pick sentences most relevant to the question (simple lexical heuristic)."""
    parts = _split_sentences(text)
    if not parts:
        return _clean_text(text)[:280]
    if len(parts) <= max_sentences:
        return " ".join(parts).strip()

    q_tokens = {t for t in re.findall(r"[a-z0-9%]+", question.lower()) if len(t) > 2}
    scored = []
    for i, p in enumerate(parts):
        p_tokens = set(re.findall(r"[a-z0-9%]+", p.lower()))
        overlap = len(q_tokens & p_tokens)
        # boost sentences containing numbers/percentages (often factual)
        has_number = 1 if re.search(r"\d", p) else 0
        scored.append((overlap, has_number, -i, i, p))
    top = sorted(scored, reverse=True)[:max_sentences]
    top_sorted = sorted(top, key=lambda x: x[3])  # restore original order
    out = " ".join(p for *_, p in top_sorted).strip()
    if len(out) > 420:
        out = out[:417].rsplit(" ", 1)[0] + "..."
    return out


def _evidence(text: str, question: str = "", max_words: int = 15) -> str:
    # Prefer the most relevant sentence as evidence source.
    parts = _split_sentences(text)
    if not parts:
        words = re.findall(r"\S+", _clean_text(text))
        return " ".join(words[:max_words]).strip()
    best = _best_sentences(" ".join(parts), question=question, max_sentences=1)
    words = re.findall(r"\S+", best)
    ev = " ".join(words[:max_words]).strip()
    return ev


def _is_definition_question(question: str) -> bool:
    q = (question or "").lower().strip()
    return bool(re.match(r"^(what is|what does|define|meaning of|explain)\b", q))


def _is_process_question(question: str) -> bool:
    q = (question or "").lower()
    return bool(re.search(r"\b(how do|how can|how to|download|statement|process|steps?)\b", q))


def generate_answer(question: str, passages: list[dict[str, Any]]) -> Answer:
    """Generate a grounded answer from retrieved passages (extractive baseline)."""
    if not passages:
        return Answer(
            text="I couldn't find this in the official documents I have.",
            kind="not_found",
        )

    top = passages[0]
    snippet = _best_sentences(str(top.get("text") or ""), question=question, max_sentences=2)
    if not snippet:
        return Answer(text="I couldn't find this in the official documents I have.", kind="not_found")

    # Compose answer (max 3 sentences total).
    if _is_process_question(question):
        tail = "For the exact steps, please refer to the linked official source."
    elif _is_definition_question(question):
        tail = "Please refer to the linked official source for the full definition."
    else:
        tail = "Please verify the exact details on the linked official source."

    answer_text = f"{snippet} {tail}".strip()
    sentences = [s for s in re.split(r"(?<=[.!?])\s+", answer_text) if s.strip()]
    answer_text = " ".join(sentences[:3]).strip()

    return Answer(
        text=answer_text,
        source_url=str(top.get("url") or ""),
        source_label=_source_label(top),
        last_updated=str(top.get("doc_date") or top.get("fetched_on") or ""),
        evidence=_evidence(str(top.get("text") or ""), question=question),
        kind="answer",
        doc_type=str(top.get("doc_type") or ""),
    )


def compose_refusal(intent: str, question: str = "") -> Answer:
    """Return a deterministic refusal/redirect answer with an educational link."""
    q = (question or "").lower()
    if intent == "PERFORMANCE_REFUSE":
        text = (
            "I don't compare or calculate returns. "
            "The official factsheet lists performance data in the required format."
        )
        label = "AMFI investor education"
        url = "https://www.amfiindia.com/investor"
    elif intent == "OUT_OF_SCOPE":
        text = (
            "I can only answer factual questions about the selected mutual fund schemes available on INDmoney. "
            "This page may help with general mutual fund basics."
        )
        label = "SEBI investor website"
        url = "https://investor.sebi.gov.in/"
    else:  # ADVICE_REFUSE / default
        text = (
            "I can only share facts from official documents, so I can't help with buy/sell/hold or suitability decisions. "
            "This page explains how investors can think about scheme selection."
        )
        label = "AMFI investor education"
        url = "https://www.amfiindia.com/investor"
        if "risk" in q:
            label = "SEBI investor charter"
            url = "https://investor.sebi.gov.in/Investor-charter.html"

    return Answer(
        text=text,
        source_url=url,
        source_label=label,
        last_updated="",
        evidence=None,
        kind="refusal",
        doc_type="edu",
    )


def not_found_answer(closest_url: str = "", closest_label: str = "Official source") -> Answer:
    return Answer(
        text="I couldn't find this in the official documents I have. Please check the linked official source.",
        source_url=closest_url,
        source_label=closest_label if closest_url else "",
        last_updated="",
        evidence=None,
        kind="not_found",
    )


def _source_label(chunk: dict[str, Any]) -> str:
    doc_type = str(chunk.get("doc_type") or "source").replace("_", " ").title()
    scheme = str(chunk.get("scheme") or "GENERAL")
    if scheme and scheme.upper() != "GENERAL":
        return f"{doc_type} · {scheme}"
    return doc_type
