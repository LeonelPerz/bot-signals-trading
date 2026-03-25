"""Tests unitarios: visibility/metrics."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from visibility.metrics import Metrics


def test_initial_summary():
    m = Metrics()
    s = m.get_summary()
    assert "Señales detectadas: 0" in s
    assert "Operaciones ejecutadas: 0" in s
    assert "Wins: 0" in s
    assert "Profit: +0.00" in s


def test_signal_and_ops():
    m = Metrics()
    m.record_signal()
    m.record_signal()
    m.record_no_signal()
    m.record_operation(demo=True)
    m.record_operation(simulated=True)
    s = m.get_summary()
    assert "Señales detectadas: 2" in s
    assert "demo=1" in s
    assert "sim=1" in s


def test_errors_in_summary():
    m = Metrics()
    m.record_error("test error")
    s = m.get_summary()
    assert "Errores: 1" in s
    assert "test error" in s


def test_win_loss_tracking():
    m = Metrics()
    m.record_operation(demo=True, win=True, profit=8.5)
    m.record_operation(demo=True, win=True, profit=7.0)
    m.record_operation(demo=True, win=False, profit=-10.0)
    assert m.wins == 2
    assert m.losses == 1
    assert m.total_profit == 5.5


def test_win_rate_in_summary():
    m = Metrics()
    m.record_operation(demo=True, win=True, profit=8.5)
    m.record_operation(demo=True, win=True, profit=7.0)
    m.record_operation(demo=True, win=False, profit=-10.0)
    s = m.get_summary()
    assert "Wins: 2" in s
    assert "Losses: 1" in s
    assert "Win rate: 66.7%" in s
    assert "Profit: +5.50" in s


def test_simulated_no_win_loss():
    m = Metrics()
    m.record_operation(simulated=True, win=None, profit=None)
    assert m.wins == 0
    assert m.losses == 0
    assert m.total_profit == 0.0
