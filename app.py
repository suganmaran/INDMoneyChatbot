"""INDmoney FactDesk - Streamlit UI (Phase 4)."""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import Any

import streamlit as st
import yaml

from src.pipeline import answer_query
from src.scheme_resolver import load_schemes

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "config" / "settings.yaml"
SCHEMES_PATH = BASE_DIR / "config" / "schemes.yaml"

EXAMPLES = [
    "What is the lock-in period for the ELSS scheme?",
    "What is the minimum SIP amount for the large-cap scheme?",
    "How do I download my capital-gains statement?",
]


def load_settings() -> dict[str, Any]:
    if not CONFIG_PATH.exists():
        return {}
    with CONFIG_PATH.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def _scheme_options() -> list[str]:
    schemes = load_schemes(SCHEMES_PATH)
    names = [str(s.get("name")) for s in schemes if s.get("name")]
    return ["All schemes"] + names


def _freshness_badge(last_updated: str, doc_type: str = "") -> tuple[str, str]:
    """Return (label, caption)."""
    if not last_updated:
        return ("Static", "Source date unavailable (general/educational source).")
    try:
        d = datetime.strptime(last_updated, "%Y-%m-%d").date()
    except Exception:
        return ("Static", "Source date unavailable (general/educational source).")

    age = (date.today() - d).days
    dt = (doc_type or "").lower()
    if dt in {"edu", "riskometer_note"}:
        return ("Static", f"Educational/regulatory source (dated {last_updated}).")
    if dt == "factsheet":
        return ("Fresh" if age <= 35 else "Check source", f"Factsheet date: {last_updated} ({age} days old).")
    if dt in {"kim", "sid"}:
        return ("Fresh" if age <= 180 else "Check source", f"Document date: {last_updated} ({age} days old).")
    if dt == "scheme_page":
        return ("Fresh" if age <= 60 else "Check source", f"Page date: {last_updated} ({age} days old).")
    return ("Static", f"Source date: {last_updated}.")


def _copy_text(answer: dict[str, Any]) -> str:
    parts = [answer.get("text", "")]
    if answer.get("source_url"):
        label = answer.get("source_label") or "Source"
        parts.append(f"Source: {label} ({answer.get('source_url')})")
    if answer.get("last_updated"):
        parts.append(f"Last updated from sources: {answer.get('last_updated')}")
    parts.append("Facts-only. No investment advice.")
    return "\n".join([p for p in parts if p])


def _render_card(role: str, item: dict[str, Any]) -> None:
    kind = item.get("kind", "answer")
    text = item.get("text", "")

    if role == "user":
        st.markdown(f"**You:** {text}")
        return

    # Card styling by kind
    if kind == "block":
        st.warning(text)
        return
    if kind == "error":
        st.error(text)
        return

    if kind == "clarify":
        st.info(text)
        chips = item.get("chips") or []
        if chips:
            st.caption("Suggested schemes:")
            cols = st.columns(min(len(chips), 3) or 1)
            for i, chip in enumerate(chips):
                cols[i % len(cols)].button(chip, key=f"chip_{item.get('id')}_{i}", disabled=True)
        return

    # answer / refusal / not_found
    if kind == "refusal":
        st.markdown("#### Answer (facts-only)")
        st.write(text)
    elif kind == "not_found":
        st.markdown("#### Answer")
        st.write(text)
    else:
        st.markdown("#### Answer")
        st.write(text)

    source_url = item.get("source_url")
    source_label = item.get("source_label") or "Source"
    last_updated = item.get("last_updated")

    meta_cols = st.columns([2, 1])
    with meta_cols[0]:
        if source_url:
            st.markdown(f"**Source:** [{source_label}]({source_url})")
        elif source_label:
            st.markdown(f"**Source:** {source_label}")
        if last_updated:
            st.caption(f"Last updated from sources: {last_updated}")
        else:
            st.caption("Last updated from sources: not available")

    with meta_cols[1]:
        badge, badge_caption = _freshness_badge(last_updated or "", item.get("doc_type", ""))
        st.markdown(f"**Freshness:** {badge}")
        st.caption(badge_caption)

    evidence = item.get("evidence")
    if evidence and kind == "answer":
        with st.expander("Show me the line (evidence peek)"):
            st.write(f"“{evidence}”")
            st.caption("Excerpt from the retrieved source passage (not a second source link).")

    with st.expander("Copy answer"):
        st.code(_copy_text(item), language=None)


def main() -> None:
    settings = load_settings()
    app_cfg = settings.get("app", {})
    name = app_cfg.get("name", "INDmoney FactDesk")
    disclaimer = app_cfg.get("disclaimer", "Facts-only. No investment advice.")
    max_chars = int(app_cfg.get("max_query_chars", 300))

    st.set_page_config(page_title=name, page_icon="📄", layout="centered")
    st.title(name)
    st.caption("Citation-first FAQ assistant for selected mutual fund schemes (MVP).")
    st.info(
        "Hi! I answer factual questions about selected mutual fund schemes on INDmoney, "
        "straight from official documents."
    )
    st.warning(disclaimer)

    # Sidebar / controls
    with st.sidebar:
        st.header("Controls")
        scheme_options = _scheme_options()
        selected_scheme = st.selectbox("Scheme filter", scheme_options, index=0)
        st.caption("Filter is used as a hint for retrieval (Phase 4 baseline).")
        if st.button("Clear chat"):
            st.session_state["messages"] = []
            st.session_state["pending_query"] = ""
            st.rerun()
        st.divider()
        st.markdown("**Scope**")
        st.write("Public AMC/SEBI/AMFI sources only. No investment advice.")

    # Session state
    if "messages" not in st.session_state:
        st.session_state["messages"] = []
    if "pending_query" not in st.session_state:
        st.session_state["pending_query"] = ""

    # Example buttons
    st.markdown("**Try an example:**")
    ex_cols = st.columns(3)
    for i, ex in enumerate(EXAMPLES):
        if ex_cols[i].button(ex, key=f"example_{i}", use_container_width=True):
            st.session_state["pending_query"] = ex

    # Input
    with st.form("query_form", clear_on_submit=False):
        query = st.text_input(
            "Ask a factual question",
            value=st.session_state.get("pending_query", ""),
            max_chars=max_chars,
            placeholder="e.g., What is the exit load for the ELSS scheme?",
            label_visibility="visible",
        )
        submitted = st.form_submit_button("Send", type="primary")

    if submitted:
        q = (query or "").strip()
        if not q:
            st.error("Please enter a question.")
        else:
            # Add scheme hint to query context for retrieval without changing user text shown
            effective_q = q
            if selected_scheme and selected_scheme != "All schemes" and selected_scheme.lower() not in q.lower():
                effective_q = f"{q} (Scheme: {selected_scheme})"

            with st.spinner("Checking official documents..."):
                try:
                    result = answer_query(effective_q)
                    msg = {
                        "role": "assistant",
                        "id": len(st.session_state["messages"]) + 1,
                        "kind": result.kind,
                        "text": result.text,
                        "source_url": result.source_url,
                        "source_label": result.source_label,
                        "last_updated": result.last_updated,
                        "evidence": result.evidence,
                        "chips": result.chips,
                        "doc_type": getattr(result, "doc_type", ""),
                    }
                except Exception:
                    result = None
                    msg = {
                        "role": "assistant",
                        "id": len(st.session_state["messages"]) + 1,
                        "kind": "error",
                        "text": "Something went wrong while checking sources. Please try again.",
                    }

            # Guard: never store raw PII in chat history.
            if getattr(result, "kind", "") == "block":
                st.session_state["messages"].append(
                    {"role": "user", "kind": "user", "text": "[Blocked: personal/account details detected]", "id": len(st.session_state["messages"])}
                )
            else:
                st.session_state["messages"].append({"role": "user", "kind": "user", "text": q, "id": len(st.session_state["messages"])})

            msg["id"] = len(st.session_state["messages"])
            st.session_state["messages"].append(msg)
            st.session_state["pending_query"] = ""
            st.session_state["query"] = ""

    # Chat/history
    st.divider()
    st.subheader("Chat")
    if not st.session_state["messages"]:
        st.caption("No messages yet. Ask a factual question or use an example above.")
    for item in st.session_state["messages"]:
        with st.container(border=True):
            _render_card(item.get("role", "assistant"), item)

    st.divider()
    st.caption(disclaimer)
    with st.expander("Full disclaimer"):
        st.write(
            "Facts-only. No investment advice. Answers are drawn from official AMC, SEBI and AMFI "
            "documents and may not reflect the latest updates. Mutual fund investments are subject to "
            "market risks; please read all scheme-related documents carefully."
        )


if __name__ == "__main__":
    main()
