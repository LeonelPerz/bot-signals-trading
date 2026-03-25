"""Tests unitarios de queries — filtros, paginación, estadísticas."""
import pytest
import pytest_asyncio

from persistence.store import SignalStore
from persistence.models import SignalRecord, TradeRecord
from persistence.queries import (
    list_signals,
    get_signal_detail,
    get_signal_trades,
    get_summary_stats,
    get_daily_stats,
    get_asset_stats,
)


@pytest_asyncio.fixture
async def store():
    s = SignalStore(":memory:")
    await s.init_db()
    yield s
    await s.close()


@pytest_asyncio.fixture
async def populated_store(store: SignalStore):
    """Store con datos de prueba: 5 señales, trades variados."""
    for i in range(5):
        asset = "EUR/USD" if i < 3 else "GBP/JPY"
        sig = SignalRecord(
            source_chat_id=100, raw_text=f"signal {i}",
            asset=asset, direction="call" if i % 2 == 0 else "put",
            confidence=0.8, status="executed",
        )
        sid = await store.save_signal(sig)
        win = i % 2 == 0
        await store.save_trade(TradeRecord(
            signal_id=sid, amount=10.0, demo=True, level=0,
            success=True, win=win, profit=8.0 if win else -10.0,
        ))
    return store


@pytest.mark.asyncio
async def test_list_signals_returns_all(populated_store: SignalStore):
    signals, total = await list_signals(populated_store.db)
    assert total == 5
    assert len(signals) == 5


@pytest.mark.asyncio
async def test_list_signals_pagination(populated_store: SignalStore):
    signals, total = await list_signals(populated_store.db, page=1, per_page=2)
    assert total == 5
    assert len(signals) == 2

    signals2, _ = await list_signals(populated_store.db, page=2, per_page=2)
    assert len(signals2) == 2

    signals3, _ = await list_signals(populated_store.db, page=3, per_page=2)
    assert len(signals3) == 1


@pytest.mark.asyncio
async def test_list_signals_filter_by_asset(populated_store: SignalStore):
    signals, total = await list_signals(populated_store.db, asset="EUR/USD")
    assert total == 3
    assert all(s["asset"] == "EUR/USD" for s in signals)


@pytest.mark.asyncio
async def test_list_signals_filter_by_status(populated_store: SignalStore):
    signals, total = await list_signals(populated_store.db, status="executed")
    assert total == 5

    signals, total = await list_signals(populated_store.db, status="expired")
    assert total == 0


@pytest.mark.asyncio
async def test_list_signals_empty(store: SignalStore):
    signals, total = await list_signals(store.db, asset="NOTHING")
    assert total == 0
    assert signals == []


@pytest.mark.asyncio
async def test_get_signal_detail(populated_store: SignalStore):
    detail = await get_signal_detail(populated_store.db, 1)
    assert detail is not None
    assert detail.id == 1
    assert detail.raw_text.startswith("signal")


@pytest.mark.asyncio
async def test_get_signal_detail_not_found(store: SignalStore):
    detail = await get_signal_detail(store.db, 999)
    assert detail is None


@pytest.mark.asyncio
async def test_get_signal_trades(populated_store: SignalStore):
    trades = await get_signal_trades(populated_store.db, 1)
    assert len(trades) == 1
    assert trades[0].signal_id == 1


@pytest.mark.asyncio
async def test_summary_stats(populated_store: SignalStore):
    stats = await get_summary_stats(populated_store.db)
    assert stats["total_signals"] == 5
    assert stats["total_executed"] == 5
    assert stats["total_trades"] == 5
    assert stats["wins"] == 3  # i=0,2,4 win
    assert stats["losses"] == 2  # i=1,3 lose
    assert stats["win_rate"] == 60.0
    assert stats["total_invested"] == 50.0
    assert stats["total_profit"] == 4.0  # 3*8 + 2*(-10) = 24-20 = 4
    assert stats["roi"] == 8.0  # 4/50*100


@pytest.mark.asyncio
async def test_summary_stats_no_data(store: SignalStore):
    stats = await get_summary_stats(store.db)
    assert stats["total_signals"] == 0
    assert stats["total_trades"] == 0
    assert stats["win_rate"] == 0.0
    assert stats["roi"] == 0.0
    assert stats["avg_profit_per_trade"] == 0.0


@pytest.mark.asyncio
async def test_summary_stats_filter_by_asset(populated_store: SignalStore):
    stats = await get_summary_stats(populated_store.db, asset="EUR/USD")
    assert stats["total_signals"] == 3


@pytest.mark.asyncio
async def test_daily_stats(populated_store: SignalStore):
    daily = await get_daily_stats(populated_store.db)
    assert len(daily) >= 1
    day = daily[0]
    assert "date" in day
    assert "trades" in day
    assert "wins" in day
    assert "profit" in day


@pytest.mark.asyncio
async def test_asset_stats(populated_store: SignalStore):
    assets = await get_asset_stats(populated_store.db)
    assert len(assets) == 2
    names = {a["asset"] for a in assets}
    assert "EUR/USD" in names
    assert "GBP/JPY" in names
