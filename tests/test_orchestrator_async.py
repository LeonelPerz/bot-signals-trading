"""Tests de integración: Orchestrator async con broker mock."""
import asyncio
import os
import sys
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime, timezone, timedelta

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from broker.adapter import PlaceOrderResult
from config.schema import Config
from ia_signals.types import IAResponse, SignalPayload
from orchestrator import Orchestrator
from telegram.types import IncomingMessage
from visibility.metrics import Metrics


def _make_config(**overrides):
    defaults = dict(
        telegram_api_id=12345678,
        telegram_api_hash="abcdef1234567890",
        telegram_phone="+5491100000000",
        telegram_source_ids=[-100],
        ia_api_url="http://ia/classify",
        ia_api_key="",
        confidence_threshold=0.7,
        trade_amount=10.0,
        demo_only=True,
        execution_enabled=True,
        quotex_email="e@e.com",
        quotex_password="p",
        quotex_headless=True,
        quotex_otc_fallback=True,
    )
    defaults.update(overrides)
    return Config(**defaults)


def _make_message(text="BUY EURUSD 1m"):
    return IncomingMessage(origin_chat_id=-100, text=text, timestamp=datetime.utcnow())


def _make_broker_mock(balance=1000.0, order_result=None, pending_result=None):
    broker = AsyncMock()
    broker.get_balance = AsyncMock(return_value=balance)
    if order_result is None:
        order_result = PlaceOrderResult(success=True, order_id="t1", win=True, profit=8.0)
    broker.place_order = AsyncMock(return_value=order_result)
    if pending_result is None:
        pending_result = PlaceOrderResult(success=True, order_id="p1", win=True, profit=8.0)
    broker.place_pending_order = AsyncMock(return_value=pending_result)
    return broker


def _fresh_entry_time():
    """Retorna un entry_time válido (2 min en el futuro) en UTC-3."""
    now = datetime.now(timezone(timedelta(hours=-3)))
    future = now + timedelta(minutes=2)
    return future.strftime("%H:%M")


@pytest.mark.asyncio
@patch("orchestrator.classify_message")
async def test_full_flow_signal_executed(mock_classify):
    signal = SignalPayload(asset="EURUSD", direction="call", expiry_seconds=60, confidence=0.9)
    mock_classify.return_value = IAResponse(is_signal=True, signal=signal)

    cfg = _make_config()
    metrics = Metrics()
    broker = _make_broker_mock()
    orch = Orchestrator(config=cfg, broker=broker, metrics=metrics)

    await orch.handle_message(_make_message())

    broker.get_balance.assert_awaited_once()
    broker.place_order.assert_awaited_once()
    args = broker.place_order.call_args
    assert args[0][0].asset == "EURUSD"
    assert args[0][1] == 10.0
    assert args[0][2] is True  # demo
    assert metrics.signals_detected == 1
    assert metrics.wins == 1
    assert metrics.total_profit == 8.0


@pytest.mark.asyncio
@patch("orchestrator.classify_message")
async def test_no_signal(mock_classify):
    mock_classify.return_value = IAResponse(is_signal=False, signal=None)

    cfg = _make_config()
    metrics = Metrics()
    broker = _make_broker_mock()
    orch = Orchestrator(config=cfg, broker=broker, metrics=metrics)

    await orch.handle_message(_make_message())

    broker.place_order.assert_not_awaited()
    assert metrics.no_signal_count == 1


@pytest.mark.asyncio
@patch("orchestrator.classify_message")
async def test_low_confidence_discarded(mock_classify):
    signal = SignalPayload(asset="EURUSD", direction="call", expiry_seconds=60, confidence=0.3)
    mock_classify.return_value = IAResponse(is_signal=True, signal=signal)

    cfg = _make_config(confidence_threshold=0.7)
    metrics = Metrics()
    broker = _make_broker_mock()
    orch = Orchestrator(config=cfg, broker=broker, metrics=metrics)

    await orch.handle_message(_make_message())

    broker.place_order.assert_not_awaited()
    assert metrics.discarded_confidence == 1


@pytest.mark.asyncio
@patch("orchestrator.classify_message")
async def test_insufficient_balance(mock_classify):
    signal = SignalPayload(asset="EURUSD", direction="put", expiry_seconds=60, confidence=0.9)
    mock_classify.return_value = IAResponse(is_signal=True, signal=signal)

    cfg = _make_config(trade_amount=100.0)
    metrics = Metrics()
    broker = _make_broker_mock(balance=5.0)
    orch = Orchestrator(config=cfg, broker=broker, metrics=metrics)

    await orch.handle_message(_make_message())

    broker.place_order.assert_not_awaited()
    assert metrics.balance_insufficient == 1


@pytest.mark.asyncio
@patch("orchestrator.classify_message")
async def test_loss_recorded(mock_classify):
    signal = SignalPayload(asset="EURUSD", direction="call", expiry_seconds=60, confidence=0.9)
    mock_classify.return_value = IAResponse(is_signal=True, signal=signal)

    loss_result = PlaceOrderResult(success=True, order_id="t2", win=False, profit=-10.0)
    cfg = _make_config()
    metrics = Metrics()
    broker = _make_broker_mock(order_result=loss_result)
    orch = Orchestrator(config=cfg, broker=broker, metrics=metrics)

    await orch.handle_message(_make_message())

    assert metrics.losses == 1
    assert metrics.total_profit == -10.0


@pytest.mark.asyncio
@patch("orchestrator.classify_message")
async def test_expired_signal_discarded(mock_classify):
    signal = SignalPayload(
        asset="AUDUSD", direction="call", expiry_seconds=300, confidence=0.95,
        entry_time="11:05", utc_offset=-3,
    )
    mock_classify.return_value = IAResponse(is_signal=True, signal=signal)

    now_utc3 = datetime.now(timezone(timedelta(hours=-3)))
    if now_utc3.hour > 11 or (now_utc3.hour == 11 and now_utc3.minute > 10):
        cfg = _make_config()
        metrics = Metrics()
        broker = _make_broker_mock()
        orch = Orchestrator(config=cfg, broker=broker, metrics=metrics)

        await orch.handle_message(_make_message())

        broker.place_order.assert_not_awaited()


@pytest.mark.asyncio
@patch("orchestrator.classify_message")
async def test_fresh_signal_with_future_entry_time_uses_pending(mock_classify):
    entry = _fresh_entry_time()
    signal = SignalPayload(
        asset="EURUSD", direction="call", expiry_seconds=60, confidence=0.9,
        entry_time=entry, utc_offset=-3,
    )
    mock_classify.return_value = IAResponse(is_signal=True, signal=signal)

    cfg = _make_config()
    metrics = Metrics()
    broker = _make_broker_mock()
    orch = Orchestrator(config=cfg, broker=broker, metrics=metrics)

    await orch.handle_message(_make_message())
    await asyncio.sleep(0.05)

    broker.place_pending_order.assert_awaited_once()
    broker.place_order.assert_not_awaited()


@pytest.mark.asyncio
@patch("orchestrator.classify_message")
async def test_signal_without_entry_time_always_valid(mock_classify):
    signal = SignalPayload(
        asset="EURUSD", direction="call", expiry_seconds=60, confidence=0.9,
        entry_time=None,
    )
    mock_classify.return_value = IAResponse(is_signal=True, signal=signal)

    cfg = _make_config()
    metrics = Metrics()
    broker = _make_broker_mock()
    orch = Orchestrator(config=cfg, broker=broker, metrics=metrics)

    await orch.handle_message(_make_message())

    broker.place_order.assert_awaited_once()


@pytest.mark.asyncio
@patch("orchestrator.classify_message")
async def test_martingale_retry_on_loss(mock_classify):
    signal = SignalPayload(
        asset="EURUSD", direction="call", expiry_seconds=60, confidence=0.9,
        max_martingale=1,
    )
    mock_classify.return_value = IAResponse(is_signal=True, signal=signal)

    loss = PlaceOrderResult(success=True, order_id="t1", win=False, profit=-10.0)
    win = PlaceOrderResult(success=True, order_id="t2", win=True, profit=16.0)

    broker = AsyncMock()
    broker.get_balance = AsyncMock(return_value=1000.0)
    broker.place_order = AsyncMock(side_effect=[loss, win])

    cfg = _make_config()
    metrics = Metrics()
    orch = Orchestrator(config=cfg, broker=broker, metrics=metrics)

    await orch.handle_message(_make_message())

    assert broker.place_order.await_count == 2
    calls = broker.place_order.call_args_list
    assert calls[0][0][1] == 10.0  # primer trade: $10
    assert calls[1][0][1] == 20.0  # martingala: $20


@pytest.mark.asyncio
@patch("orchestrator.classify_message")
async def test_martingale_not_triggered_on_win(mock_classify):
    signal = SignalPayload(
        asset="EURUSD", direction="call", expiry_seconds=60, confidence=0.9,
        max_martingale=2,
    )
    mock_classify.return_value = IAResponse(is_signal=True, signal=signal)

    cfg = _make_config()
    metrics = Metrics()
    broker = _make_broker_mock()
    orch = Orchestrator(config=cfg, broker=broker, metrics=metrics)

    await orch.handle_message(_make_message())

    assert broker.place_order.await_count == 1


@pytest.mark.asyncio
@patch("orchestrator.classify_message")
async def test_martingale_after_pending_uses_place_order(mock_classify):
    """Tras un pending que pierde, la martingala usa place_order (buy directo)."""
    entry = _fresh_entry_time()
    signal = SignalPayload(
        asset="GBPJPY_otc", direction="call", expiry_seconds=300, confidence=0.9,
        entry_time=entry, utc_offset=-3, max_martingale=1,
    )
    mock_classify.return_value = IAResponse(is_signal=True, signal=signal)

    pending_loss = PlaceOrderResult(success=True, order_id="p1", win=False, profit=-10.0)
    mg_win = PlaceOrderResult(success=True, order_id="t2", win=True, profit=16.0)

    broker = AsyncMock()
    broker.get_balance = AsyncMock(return_value=1000.0)
    broker.place_pending_order = AsyncMock(return_value=pending_loss)
    broker.place_order = AsyncMock(return_value=mg_win)

    cfg = _make_config()
    metrics = Metrics()
    orch = Orchestrator(config=cfg, broker=broker, metrics=metrics)

    await orch.handle_message(_make_message())
    await asyncio.sleep(0.05)

    broker.place_pending_order.assert_awaited_once()
    broker.place_order.assert_awaited_once()
    mg_call = broker.place_order.call_args
    assert mg_call[0][1] == 20.0


@pytest.mark.asyncio
@patch("orchestrator.classify_message")
async def test_signal_no_entry_time_uses_place_order(mock_classify):
    """Sin entry_time, se usa place_order inmediato (no pending)."""
    signal = SignalPayload(
        asset="EURUSD", direction="call", expiry_seconds=60, confidence=0.9,
        entry_time=None,
    )
    mock_classify.return_value = IAResponse(is_signal=True, signal=signal)

    cfg = _make_config()
    metrics = Metrics()
    broker = _make_broker_mock()
    orch = Orchestrator(config=cfg, broker=broker, metrics=metrics)

    await orch.handle_message(_make_message())

    broker.place_order.assert_awaited_once()
    broker.place_pending_order.assert_not_awaited()


def test_compute_entry_datetime_basic():
    result = Orchestrator._compute_entry_datetime("19:30", -3)
    assert result is not None
    assert result.tzinfo == timezone.utc
    assert result.hour == 22 or result.hour == 22  # 19:30 UTC-3 = 22:30 UTC
    assert result.minute == 30


def test_compute_entry_datetime_none():
    assert Orchestrator._compute_entry_datetime(None, -3) is None
    assert Orchestrator._compute_entry_datetime("", -3) is None


def test_compute_entry_datetime_invalid():
    assert Orchestrator._compute_entry_datetime("invalid", -3) is None
    assert Orchestrator._compute_entry_datetime("25:99", -3) is None


def test_compute_entry_datetime_different_offsets():
    r0 = Orchestrator._compute_entry_datetime("12:00", 0)
    r_neg5 = Orchestrator._compute_entry_datetime("12:00", -5)
    assert r0 is not None and r_neg5 is not None
    assert r0.hour == 12
    assert r_neg5.hour == 17
