"""PII shield tests."""

from src.pii import detect_pii


def test_pii_blocks_pan():
    assert detect_pii("My PAN is ABCDE1234F").matched is True


def test_pii_blocks_phone():
    assert detect_pii("Call me at 9876543210").matched is True


def test_pii_blocks_email():
    assert detect_pii("my email is test@example.com").matched is True


def test_pii_blocks_aadhaar():
    assert detect_pii("aadhaar 1234 5678 9012").matched is True


def test_pii_allows_normal_question():
    assert detect_pii("What is exit load for ELSS?").matched is False
