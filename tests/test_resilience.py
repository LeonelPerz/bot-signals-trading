"""Tests de resiliencia: retry, timeouts, queue, shutdown seguro."""
import asyncio
import os
import sys
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from broker.adapter import PlaceOrderResult
from config.schema import Config
from ia_signals.types import IAResponse, SignalPayload
from orchestrator import Orchestrator
from telegram.types import IncomingMessage
from visibility.metrics import Metrics
from datetime import datetime, timezone, timedelta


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
    return IncomingMessage(origin_chat_id=-100, text=text, timestamp=datetime.now(timezone.utc))


# ---------------------------------------------------------------------------
# Broker: _ensure_connected
# ---------------------------------------------------------------------------

class TestBrokerEnsureConnected:

    @pytest.mark.asyncio
    async def test_ensure_connected_when_connected(self):
        from broker.quotex_impl import QuotexAdapter
        adapter = QuotexAdapter("e@e.com", "pass")
        adapter._connected = True
        adapter._client = MagicMock()
        await adapter._ensure_connected()

    @pytest.mark.asyncio
    async def test_ensure_connected_reconnects_when_disconnected(self):
        from broker.quotex_impl import QuotexAdapter
        adapter = QuotexAdapter("e@e.com", "pass")
        adapter._connected = False
        adapter._client = None

        mock_client = MagicMock()
        mock_client.connect = AsyncMock(return_value=(True, "ok"))

        with patch("broker.quotex_impl.Quotex", return_value=mock_client):
            await adapter._ensure_connected()

        assert adapter._connected is True


# ---------------------------------------------------------------------------
# Broker: timeouts
# ---------------------------------------------------------------------------

class TestBrokerTimeouts:

    @pytest.mark.asyncio
    async def test_buy_timeout_returns_failure(self):
        from broker.quotex_impl import QuotexAdapter
        adapter = QuotexAdapter("e@e.com", "pass")
        adapter._connected = True
        adapter._client = MagicMock()
        adapter._client.change_account = AsyncMock()
        adapter._client.get_available_asset = AsyncMock(return_value=("EURUSD", (1, 2, True)))

        async def slow_buy(*a, **kw):
            await asyncio.sleep(100)

        adapter._client.buy = slow_buy

        signal = SignalPayload(asset="EURUSD", direction="call", expiry_seconds=60, confidence=0.9)

        with patch("broker.quotex_impl.BUY_TIMEOUT", 0.1):
            result = await adapter.place_order(signal, 10.0, True)

        assert result.success is False
        assert "Timeout" in result.error
        assert adapter._connected is False

    @pytest.mark.asyncio
    async def test_check_win_timeout_returns_partial(self):
        from broker.quotex_impl import QuotexAdapter
        adapter = QuotexAdapter("e@e.com", "pass")
        adapter._connected = True
        adapter._client = MagicMock()
        adapter._client.change_account = AsyncMock()
        adapter._client.get_available_asset = AsyncMock(return_value=("EURUSD", (1, 2, True)))
        adapter._client.buy = AsyncMock(return_value=(True, {"id": "order123"}))

        async def slow_check(*a, **kw):
            await asyncio.sleep(100)

        adapter._client.check_win = slow_check

        signal = SignalPayload(asset="EURUSD", direction="call", expiry_seconds=60, confidence=0.9)

        with patch("broker.quotex_impl.CHECK_WIN_TIMEOUT", 0.1):
            result = await adapter.place_order(signal, 10.0, True)

        assert result.success is True
        assert result.order_id == "order123"
        assert result.win is None


# ---------------------------------------------------------------------------
# Orchestrator: balance re-check en martingala
# ---------------------------------------------------------------------------

class TestMartingaleBalanceReCheck:

    @pytest.mark.asyncio
    @patch("orchestrator.classify_message")
    async def test_martingale_stops_if_balance_insufficient(self, mock_classify):
        signal = SignalPayload(
            asset="EURUSD", direction="call", expiry_seconds=60, confidence=0.9,
            max_martingale=2,
        )
        mock_classify.return_value = IAResponse(is_signal=True, signal=signal)

        loss = PlaceOrderResult(success=True, order_id="t1", win=False, profit=-10.0)

        broker = AsyncMock()
        broker.get_balance = AsyncMock(side_effect=[1000.0, 5.0])
        broker.place_order = AsyncMock(return_value=loss)

        cfg = _make_config()
        metrics = Metrics()
        orch = Orchestrator(config=cfg, broker=broker, metrics=metrics)

        await orch.handle_message(_make_message())

        assert broker.place_order.await_count == 1

    @pytest.mark.asyncio
    @patch("orchestrator.classify_message")
    async def test_martingale_continues_if_balance_sufficient(self, mock_classify):
        signal = SignalPayload(
            asset="EURUSD", direction="call", expiry_seconds=60, confidence=0.9,
            max_martingale=1,
        )
        mock_classify.return_value = IAResponse(is_signal=True, signal=signal)

        loss = PlaceOrderResult(success=True, order_id="t1", win=False, profit=-10.0)
        win = PlaceOrderResult(success=True, order_id="t2", win=True, profit=16.0)

        broker = AsyncMock()
        broker.get_balance = AsyncMock(side_effect=[1000.0, 500.0])
        broker.place_order = AsyncMock(side_effect=[loss, win])

        cfg = _make_config()
        metrics = Metrics()
        orch = Orchestrator(config=cfg, broker=broker, metrics=metrics)

        await orch.handle_message(_make_message())

        assert broker.place_order.await_count == 2


# ---------------------------------------------------------------------------
# Orchestrator: _update_signal_status helper
# ---------------------------------------------------------------------------

class TestUpdateSignalStatus:

    @pytest.mark.asyncio
    async def test_update_with_store(self):
        store = AsyncMock()
        orch = Orchestrator(
            config=_make_config(),
            broker=AsyncMock(),
            metrics=Metrics(),
            store=store,
        )
        await orch._update_signal_status(42, "executed")
        store.update_signal_status.assert_awaited_once_with(42, "executed")

    @pytest.mark.asyncio
    async def test_update_without_store_is_noop(self):
        orch = Orchestrator(
            config=_make_config(),
            broker=AsyncMock(),
            metrics=Metrics(),
            store=None,
        )
        await orch._update_signal_status(42, "executed")

    @pytest.mark.asyncio
    async def test_update_with_none_signal_id_is_noop(self):
        store = AsyncMock()
        orch = Orchestrator(
            config=_make_config(),
            broker=AsyncMock(),
            metrics=Metrics(),
            store=store,
        )
        await orch._update_signal_status(None, "executed")
        store.update_signal_status.assert_not_awaited()


# ---------------------------------------------------------------------------
# Telegram: Queue message processing
# ---------------------------------------------------------------------------

class TestTelegramQueue:

    @pytest.mark.asyncio
    async def test_queue_processes_messages_in_order(self):
        processed = []

        async def handler(msg: IncomingMessage):
            processed.append(msg.text)

        queue: asyncio.Queue = asyncio.Queue(maxsize=10)

        async def worker():
            while True:
                msg = await queue.get()
                try:
                    await handler(msg)
                finally:
                    queue.task_done()

        task = asyncio.create_task(worker())

        for i in range(5):
            msg = IncomingMessage(origin_chat_id=-100, text=f"msg-{i}", timestamp=datetime.now(timezone.utc))
            await queue.put(msg)

        await queue.join()
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass

        assert processed == [f"msg-{i}" for i in range(5)]

    @pytest.mark.asyncio
    async def test_queue_full_does_not_crash(self):
        queue: asyncio.Queue = asyncio.Queue(maxsize=2)
        msg = IncomingMessage(origin_chat_id=-100, text="test", timestamp=datetime.now(timezone.utc))

        await queue.put(msg)
        await queue.put(msg)

        try:
            queue.put_nowait(msg)
            overflow = False
        except asyncio.QueueFull:
            overflow = True

        assert overflow is True


# ---------------------------------------------------------------------------
# Shutdown: _safe_cleanup
# ---------------------------------------------------------------------------

class TestSafeCleanup:

    @pytest.mark.asyncio
    async def test_safe_cleanup_completes_normally(self):
        called = False

        async def cleanup():
            nonlocal called
            called = True

        from main import _safe_cleanup
        await _safe_cleanup(cleanup(), "test")
        assert called is True

    @pytest.mark.asyncio
    async def test_safe_cleanup_handles_timeout(self):
        async def slow():
            await asyncio.sleep(100)

        from main import _safe_cleanup
        with patch("main.SHUTDOWN_STEP_TIMEOUT", 0.1):
            await _safe_cleanup(slow(), "slow-test")

    @pytest.mark.asyncio
    async def test_safe_cleanup_handles_exception(self):
        async def failing():
            raise RuntimeError("test error")

        from main import _safe_cleanup
        await _safe_cleanup(failing(), "fail-test")
