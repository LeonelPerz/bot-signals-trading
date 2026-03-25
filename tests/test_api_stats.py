"""Tests de API endpoints de estadísticas."""
import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport

from persistence.store import SignalStore
from persistence.models import SignalRecord, TradeRecord


@pytest_asyncio.fixture
async def populated_app():
    store = SignalStore(":memory:")
    await store.init_db()

    for i in range(4):
        sid = await store.save_signal(SignalRecord(
            source_chat_id=100, raw_text=f"s{i}",
            asset="EUR/USD" if i < 2 else "BTC/USD",
            direction="call", confidence=0.9, status="executed",
        ))
        await store.save_trade(TradeRecord(
            signal_id=sid, amount=10.0, demo=True, level=0,
            success=True, win=i < 3, profit=8.0 if i < 3 else -10.0,
        ))

    from api.app import app
    app.state.db = store.db
    yield app
    await store.close()


@pytest_asyncio.fixture
async def empty_app():
    store = SignalStore(":memory:")
    await store.init_db()

    from api.app import app
    app.state.db = store.db
    yield app
    await store.close()


@pytest.mark.asyncio
async def test_summary_stats(populated_app):
    transport = ASGITransport(app=populated_app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/stats/summary")
    assert resp.status_code == 200
    body = resp.json()
    assert body["total_trades"] == 4
    assert body["wins"] == 3
    assert body["losses"] == 1
    assert body["win_rate"] == 75.0


@pytest.mark.asyncio
async def test_summary_stats_with_asset_filter(populated_app):
    transport = ASGITransport(app=populated_app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/stats/summary?asset=EUR/USD")
    body = resp.json()
    assert body["total_signals"] == 2


@pytest.mark.asyncio
async def test_summary_stats_empty(empty_app):
    transport = ASGITransport(app=empty_app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/stats/summary")
    body = resp.json()
    assert body["total_trades"] == 0
    assert body["win_rate"] == 0.0
    assert body["roi"] == 0.0


@pytest.mark.asyncio
async def test_daily_stats(populated_app):
    transport = ASGITransport(app=populated_app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/stats/daily")
    assert resp.status_code == 200
    body = resp.json()
    assert isinstance(body, list)
    assert len(body) >= 1


@pytest.mark.asyncio
async def test_asset_stats(populated_app):
    transport = ASGITransport(app=populated_app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/stats/assets")
    assert resp.status_code == 200
    body = resp.json()
    assert isinstance(body, list)
    assert len(body) == 2
    names = {a["asset"] for a in body}
    assert "EUR/USD" in names
    assert "BTC/USD" in names
