"""Validator tests."""

from src.models import Answer
from src.validator import validate


def test_validator_accepts_grounded_answer():
    passages = [{"text": "Exit load is 1% if redeemed within 1 year."}]
    ans = Answer(
        text="Exit load is 1% if redeemed within 1 year. Please verify the exact details on the linked official source.",
        source_url="https://www.amfiindia.com/investor",
        source_label="Edu",
        last_updated="2026-01-01",
        kind="answer",
    )
    res = validate(ans, passages=passages, allowed_domains=["amfiindia.com"])
    assert res.ok is True


def test_validator_rejects_bad_domain():
    ans = Answer(text="Test.", source_url="https://example.com/x", kind="answer", last_updated="2026-01-01")
    res = validate(ans, passages=[{"text": "Test."}], allowed_domains=["amfiindia.com"])
    assert res.ok is False
