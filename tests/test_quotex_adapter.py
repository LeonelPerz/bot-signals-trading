"""Tests unitarios: QuotexAdapter con mocks de pyquotex."""
import os
import sys
from types import ModuleType
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

# Mock pyquotex before importing QuotexAdapter
_pyquotex = ModuleType("pyquotex")
_stable_api = ModuleType("pyquotex.stable_api")
_stable_api.Quotex = MagicMock()
_pyquotex.stable_api = _stable_api

_config = ModuleType("pyquotex.config")
_config.load_session = MagicMock(return_value={"cookies": None, "token": None, "user_agent": "test"})
_pyquotex.config = _config

_http = ModuleType("pyquotex.http")
_login = ModuleType("pyquotex.http.login")
_login.Login = MagicMock()
_http.login = _login
_pyquotex.http = _http

sys.modules["pyquotex"] = _pyquotex
sys.modules["pyquotex.stable_api"] = _stable_api
sys.modules["pyquotex.config"] = _config
sys.modules["pyquotex.http"] = _http
sys.modules["pyquotex.http.login"] = _login

from broker.quotex_impl import QuotexAdapter
from ia_signals.types import SignalPayload
from broker.adapter import PlaceOrderResult


def _make_signal(**overrides):
    defaults = dict(asset="EURUSD", direction="call", expiry_seconds=60, confidence=0.85)
    defaults.update(overrides)
    return SignalPayload(**defaults)


@pytest.fixture(autouse=True)
def reset_quotex_mock():
    """Create a fresh mock Quotex instance for each test."""
    instance = MagicMock()
    instance.connect = AsyncMock(return_value=(True, "OK"))
    instance.close = AsyncMock()
    instance.get_balance = AsyncMock(return_value=1000.0)
    instance.change_account = AsyncMock()
    instance.get_available_asset = AsyncMock(return_value=("EURUSD", (1, "EURUSD", True)))
    instance.buy = AsyncMock(return_value=(True, {"id": 12345}))
    instance.check_win = AsyncMock(return_value="win")
    instance.get_profit = MagicMock(return_value=8.5)
    _stable_api.Quotex.return_value = instance
    yield instance


@pytest.mark.asyncio
async def test_connect_success(reset_quotex_mock):
    adapter = QuotexAdapter(email="test@test.com", password="pass")
    await adapter.connect()
    reset_quotex_mock.connect.assert_awaited_once()
    assert adapter._connected is True


@pytest.mark.asyncio
async def test_connect_failure(reset_quotex_mock):
    reset_quotex_mock.connect = AsyncMock(return_value=(False, "Invalid credentials"))
    adapter = QuotexAdapter(email="bad@test.com", password="wrong")
    with pytest.raises(ConnectionError, match="Invalid credentials"):
        await adapter.connect()
    assert adapter._connected is False


@pytest.mark.asyncio
async def test_disconnect(reset_quotex_mock):
    adapter = QuotexAdapter(email="test@test.com", password="pass")
    await adapter.connect()
    await adapter.disconnect()
    reset_quotex_mock.close.assert_awaited_once()
    assert adapter._connected is False


@pytest.mark.asyncio
async def test_get_balance(reset_quotex_mock):
    adapter = QuotexAdapter(email="test@test.com", password="pass")
    await adapter.connect()
    balance = await adapter.get_balance()
    assert balance == 1000.0


@pytest.mark.asyncio
async def test_place_order_success_win(reset_quotex_mock):
    adapter = QuotexAdapter(email="test@test.com", password="pass")
    await adapter.connect()

    signal = _make_signal()
    result = await adapter.place_order(signal, amount=10, demo=True)

    assert result.success is True
    assert result.order_id == "12345"
    assert result.win is True
    assert result.profit == 8.5
    reset_quotex_mock.change_account.assert_awaited_with("PRACTICE")
    reset_quotex_mock.buy.assert_awaited_once_with(10, "EURUSD", "call", 60)
    reset_quotex_mock.check_win.assert_awaited_once_with(12345)


@pytest.mark.asyncio
async def test_place_order_asset_closed_otc_fallback(reset_quotex_mock):
    reset_quotex_mock.get_available_asset = AsyncMock(
        return_value=("EURUSD_otc", (1, "EURUSD_otc", True))
    )
    adapter = QuotexAdapter(email="test@test.com", password="pass", otc_fallback=True)
    await adapter.connect()

    signal = _make_signal()
    result = await adapter.place_order(signal, amount=10, demo=True)

    assert result.success is True
    reset_quotex_mock.get_available_asset.assert_awaited_with("EURUSD", force_open=True)
    reset_quotex_mock.buy.assert_awaited_once_with(10, "EURUSD_otc", "call", 60)


@pytest.mark.asyncio
async def test_place_order_asset_both_closed(reset_quotex_mock):
    reset_quotex_mock.get_available_asset = AsyncMock(
        return_value=("EURUSD", (None, None, False))
    )
    adapter = QuotexAdapter(email="test@test.com", password="pass", otc_fallback=True)
    await adapter.connect()

    signal = _make_signal()
    result = await adapter.place_order(signal, amount=10, demo=True)

    assert result.success is False
    assert "cerrado" in result.error


@pytest.mark.asyncio
async def test_place_order_trade_rejected(reset_quotex_mock):
    reset_quotex_mock.buy = AsyncMock(return_value=(False, "insufficient funds"))
    adapter = QuotexAdapter(email="test@test.com", password="pass")
    await adapter.connect()

    signal = _make_signal()
    result = await adapter.place_order(signal, amount=10, demo=False)

    assert result.success is False
    assert "rechazado" in result.error.lower()


@pytest.mark.asyncio
async def test_place_order_put_direction(reset_quotex_mock):
    adapter = QuotexAdapter(email="test@test.com", password="pass")
    await adapter.connect()

    signal = _make_signal(direction="put")
    await adapter.place_order(signal, amount=5, demo=True)

    reset_quotex_mock.buy.assert_awaited_once_with(5, "EURUSD", "put", 60)


@pytest.mark.asyncio
async def test_place_order_real_account(reset_quotex_mock):
    adapter = QuotexAdapter(email="test@test.com", password="pass")
    await adapter.connect()

    signal = _make_signal()
    await adapter.place_order(signal, amount=10, demo=False)

    reset_quotex_mock.change_account.assert_awaited_with("REAL")


@pytest.mark.asyncio
async def test_place_order_rejection_includes_reason(reset_quotex_mock):
    reset_quotex_mock.buy = AsyncMock(return_value=(False, "market closed"))
    adapter = QuotexAdapter(email="test@test.com", password="pass")
    await adapter.connect()

    signal = _make_signal()
    result = await adapter.place_order(signal, amount=10, demo=True)

    assert result.success is False
    assert "market closed" in result.error


class TestUtcToQuotexLocal:
    """Tests for the ISO UTC → PyQuotex local time format conversion."""

    def test_utc_minus_3(self):
        result = QuotexAdapter._utc_to_quotex_local("2026-03-14T05:05:00.000Z", -10800)
        assert result == "14/03 02:05:00"

    def test_utc_plus_0(self):
        result = QuotexAdapter._utc_to_quotex_local("2026-03-14T05:05:00.000Z", 0)
        assert result == "14/03 05:05:00"

    def test_utc_plus_3(self):
        result = QuotexAdapter._utc_to_quotex_local("2026-03-14T05:05:00.000Z", 10800)
        assert result == "14/03 08:05:00"

    def test_date_rollover_backwards(self):
        result = QuotexAdapter._utc_to_quotex_local("2026-03-14T01:30:00.000Z", -10800)
        assert result == "13/03 22:30:00"

    def test_midnight_boundary(self):
        result = QuotexAdapter._utc_to_quotex_local("2026-03-14T03:00:00.000Z", -10800)
        assert result == "14/03 00:00:00"


@pytest.mark.asyncio
async def test_place_pending_order_formats_time(reset_quotex_mock):
    """Verify that place_pending_order converts ISO UTC to PyQuotex local format."""
    profile = MagicMock()
    profile.offset = -10800
    reset_quotex_mock.get_profile = AsyncMock(return_value=profile)
    reset_quotex_mock.open_pending = AsyncMock(
        return_value=(True, {"pending": {"ticket": "PND-99"}})
    )
    reset_quotex_mock.check_win = AsyncMock(return_value="win")
    reset_quotex_mock.get_profit = MagicMock(return_value=8.5)

    adapter = QuotexAdapter(email="test@test.com", password="pass")
    await adapter.connect()

    signal = _make_signal(expiry_seconds=300)
    result = await adapter.place_pending_order(
        signal, amount=10, demo=True, open_time_utc="2026-03-14T05:05:00.000Z"
    )

    reset_quotex_mock.open_pending.assert_awaited_once_with(
        10, "EURUSD", "call", 300, "14/03 02:05:00"
    )
    assert result.success is True
    assert result.order_id == "PND-99"
