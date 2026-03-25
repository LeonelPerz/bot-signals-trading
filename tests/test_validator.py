"""Tests unitarios: ia_signals/validator."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from ia_signals.types import SignalPayload
from ia_signals.validator import validate_signal


def test_valid_signal():
    signal = SignalPayload(asset="EUR/USD", direction="call", expiry_seconds=60, confidence=0.8)
    assert validate_signal(signal) is None


def test_invalid_direction():
    signal = SignalPayload(asset="EUR/USD", direction="sell", expiry_seconds=60, confidence=0.8)
    err = validate_signal(signal)
    assert err is not None
    assert "direction" in err


def test_negative_expiry():
    signal = SignalPayload(asset="EUR/USD", direction="call", expiry_seconds=-1, confidence=0.8)
    err = validate_signal(signal)
    assert err is not None
    assert "expiry_seconds" in err


def test_confidence_out_of_range():
    signal = SignalPayload(asset="EUR/USD", direction="put", expiry_seconds=120, confidence=1.5)
    err = validate_signal(signal)
    assert err is not None
    assert "confidence" in err


def test_empty_asset():
    signal = SignalPayload(asset="", direction="call", expiry_seconds=60, confidence=0.5)
    err = validate_signal(signal)
    assert err is not None
    assert "asset" in err
