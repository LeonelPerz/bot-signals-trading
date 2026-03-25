"""Tests unitarios de SignalStore — CRUD sobre SQLite in-memory."""
import pytest
import pytest_asyncio

from persistence.store import SignalStore
from persistence.models import SignalRecord, TradeRecord


@pytest_asyncio.fixture
async def store():
    s = SignalStore(":memory:")
    await s.init_db()
    yield s
    await s.close()


@pytest.mark.asyncio
async def test_init_db_creates_tables(store: SignalStore):
    rows = await store.db.execute_fetchall(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
    )
    names = {r[0] for r in rows}
    assert "sessions" in names
    assert "signals" in names
    assert "trades" in names


@pytest.mark.asyncio
async def test_init_db_idempotent(store: SignalStore):
    """Llamar init_db dos veces no rompe nada."""
    await store.init_db()
    rows = await store.db.execute_fetchall("SELECT COUNT(*) FROM signals")
    assert rows[0][0] == 0


@pytest.mark.asyncio
async def test_save_signal_returns_id(store: SignalStore):
    sig = SignalRecord(
        source_chat_id=123, raw_text="BUY EUR/USD", asset="EUR/USD",
        direction="call", confidence=0.85, status="detected",
    )
    sid = await store.save_signal(sig)
    assert isinstance(sid, int)
    assert sid >= 1


@pytest.mark.asyncio
async def test_update_signal_status(store: SignalStore):
    sig = SignalRecord(source_chat_id=1, raw_text="x", asset="X", direction="call", status="detected")
    sid = await store.save_signal(sig)
    await store.update_signal_status(sid, "executed")

    rows = await store.db.execute_fetchall("SELECT status FROM signals WHERE id = ?", (sid,))
    assert rows[0][0] == "executed"


@pytest.mark.asyncio
async def test_save_trade_with_signal_reference(store: SignalStore):
    sig = SignalRecord(source_chat_id=1, raw_text="x", asset="A", direction="put", status="executed")
    sid = await store.save_signal(sig)

    trade = TradeRecord(signal_id=sid, amount=10.0, demo=True, level=0, success=True, win=True, profit=8.0)
    tid = await store.save_trade(trade)
    assert isinstance(tid, int)

    rows = await store.db.execute_fetchall("SELECT signal_id, amount, win, profit FROM trades WHERE id = ?", (tid,))
    assert rows[0][0] == sid
    assert rows[0][1] == 10.0
    assert rows[0][2] == 1  # True stored as int
    assert rows[0][3] == 8.0


@pytest.mark.asyncio
async def test_start_and_end_session(store: SignalStore):
    session_id = await store.start_session(initial_balance=1000.0)
    assert isinstance(session_id, int)

    rows = await store.db.execute_fetchall("SELECT ended_at FROM sessions WHERE id = ?", (session_id,))
    assert rows[0][0] is None

    await store.end_session(session_id)
    rows = await store.db.execute_fetchall("SELECT ended_at FROM sessions WHERE id = ?", (session_id,))
    assert rows[0][0] is not None
