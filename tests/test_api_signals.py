"""Tests de API endpoints de señales y trades."""
import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport

from persistence.store import SignalStore
from persistence.models import SignalRecord, TradeRecord


@pytest_asyncio.fixture
async def populated_app():
    store = SignalStore(":memory:")
    await store.init_db()

    for i in range(5):
        sid = await store.save_signal(SignalRecord(
            source_chat_id=100, raw_text=f"signal {i}",
            asset="EUR/USD" if i < 3 else "GBP/JPY",
            direction="call", confidence=0.8, status="executed",
        ))
        await store.save_trade(TradeRecord(
            signal_id=sid, amount=10.0, demo=True, level=0,
            success=True, win=i % 2 == 0, profit=8.0 if i % 2 == 0 else -10.0,
        ))

    from api.app import app
    app.state.db = store.db
    yield app
    await store.close()


@pytest.mark.asyncio
async def test_get_signals(populated_app):
    transport = ASGITransport(app=populated_app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/signals")
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 5
    assert len(body["data"]) == 5
    assert body["page"] == 1


@pytest.mark.asyncio
async def test_get_signals_filter_asset(populated_app):
    transport = ASGITransport(app=populated_app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/signals?asset=EUR/USD")
    body = resp.json()
    assert body["total"] == 3


@pytest.mark.asyncio
async def test_get_signals_pagination(populated_app):
    transport = ASGITransport(app=populated_app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/signals?page=1&per_page=2")
    body = resp.json()
    assert body["total"] == 5
    assert len(body["data"]) == 2
    assert body["total_pages"] == 3


@pytest.mark.asyncio
async def test_get_signal_detail(populated_app):
    transport = ASGITransport(app=populated_app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/signals/1")
    assert resp.status_code == 200
    body = resp.json()
    assert body["id"] == 1
    assert "trades" in body
    assert len(body["trades"]) == 1


@pytest.mark.asyncio
async def test_get_signal_detail_404(populated_app):
    transport = ASGITransport(app=populated_app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/signals/999")
    assert resp.status_code == 404
