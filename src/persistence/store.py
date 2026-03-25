"""SignalStore — capa de persistencia async sobre SQLite."""
from __future__ import annotations

import aiosqlite

from .models import BalanceSnapshot, PendingOpRecord, SignalRecord, TradeRecord

_SCHEMA = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at TEXT NOT NULL DEFAULT (datetime('now')),
    ended_at TEXT,
    initial_balance REAL
);

CREATE TABLE IF NOT EXISTS signals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER REFERENCES sessions(id),
    source_chat_id INTEGER NOT NULL,
    raw_text TEXT NOT NULL,
    asset TEXT NOT NULL DEFAULT '',
    direction TEXT NOT NULL DEFAULT '',
    expiry_seconds INTEGER NOT NULL DEFAULT 60,
    confidence REAL NOT NULL DEFAULT 0.0,
    comment TEXT,
    entry_time TEXT,
    utc_offset INTEGER,
    max_martingale INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'detected',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    chat_name TEXT
);

CREATE INDEX IF NOT EXISTS idx_signals_created_at ON signals(created_at);
CREATE INDEX IF NOT EXISTS idx_signals_asset ON signals(asset);
CREATE INDEX IF NOT EXISTS idx_signals_status ON signals(status);

CREATE TABLE IF NOT EXISTS trades (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    signal_id INTEGER NOT NULL REFERENCES signals(id),
    amount REAL NOT NULL,
    demo INTEGER NOT NULL DEFAULT 1,
    simulated INTEGER NOT NULL DEFAULT 0,
    level INTEGER NOT NULL DEFAULT 0,
    success INTEGER NOT NULL DEFAULT 0,
    win INTEGER,
    profit REAL,
    order_id TEXT,
    error TEXT,
    executed_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_trades_signal_id ON trades(signal_id);
CREATE INDEX IF NOT EXISTS idx_trades_executed_at ON trades(executed_at);

CREATE TABLE IF NOT EXISTS pending_ops (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    signal_id INTEGER REFERENCES signals(id),
    asset TEXT NOT NULL DEFAULT '',
    direction TEXT NOT NULL DEFAULT '',
    expiry_seconds INTEGER NOT NULL DEFAULT 60,
    amount REAL NOT NULL DEFAULT 0,
    demo INTEGER NOT NULL DEFAULT 1,
    chat_name TEXT,
    status TEXT NOT NULL DEFAULT 'waiting',
    current_level INTEGER NOT NULL DEFAULT 0,
    max_level INTEGER NOT NULL DEFAULT 0,
    open_time_utc TEXT,
    started_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS balance_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    balance REAL NOT NULL,
    demo INTEGER NOT NULL DEFAULT 1,
    captured_at TEXT NOT NULL DEFAULT (datetime('now'))
);
"""

_MIGRATIONS = [
    "ALTER TABLE signals ADD COLUMN chat_name TEXT",
]


class SignalStore:
    """Acceso async a la base de datos SQLite de señales y trades."""

    def __init__(self, db_path: str = "signals.db") -> None:
        self._db_path = db_path
        self._db: aiosqlite.Connection | None = None

    @property
    def db(self) -> aiosqlite.Connection:
        if self._db is None:
            raise RuntimeError("SignalStore not initialized — call init_db() first")
        return self._db

    async def init_db(self) -> None:
        self._db = await aiosqlite.connect(self._db_path)
        self._db.row_factory = aiosqlite.Row
        for statement in _SCHEMA.strip().split(";"):
            stmt = statement.strip()
            if stmt:
                await self._db.execute(stmt)
        await self._db.commit()
        await self._run_migrations()

    async def close(self) -> None:
        if self._db:
            await self._db.close()
            self._db = None

    async def start_session(self, initial_balance: float | None = None) -> int:
        cursor = await self.db.execute(
            "INSERT INTO sessions (initial_balance) VALUES (?)",
            (initial_balance,),
        )
        await self.db.commit()
        return cursor.lastrowid  # type: ignore[return-value]

    async def end_session(self, session_id: int) -> None:
        await self.db.execute(
            "UPDATE sessions SET ended_at = datetime('now') WHERE id = ?",
            (session_id,),
        )
        await self.db.commit()

    async def _run_migrations(self) -> None:
        for sql in _MIGRATIONS:
            try:
                await self.db.execute(sql)
                await self.db.commit()
            except Exception:
                pass

    async def save_signal(self, signal: SignalRecord) -> int:
        if signal.created_at:
            sql = """INSERT INTO signals
                     (session_id, source_chat_id, raw_text, asset, direction,
                      expiry_seconds, confidence, comment, entry_time, utc_offset,
                      max_martingale, status, created_at, chat_name)
                     VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"""
            params = (
                signal.session_id, signal.source_chat_id, signal.raw_text,
                signal.asset, signal.direction, signal.expiry_seconds,
                signal.confidence, signal.comment, signal.entry_time,
                signal.utc_offset, signal.max_martingale, signal.status,
                signal.created_at, signal.chat_name,
            )
        else:
            sql = """INSERT INTO signals
                     (session_id, source_chat_id, raw_text, asset, direction,
                      expiry_seconds, confidence, comment, entry_time, utc_offset,
                      max_martingale, status, chat_name)
                     VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"""
            params = (
                signal.session_id, signal.source_chat_id, signal.raw_text,
                signal.asset, signal.direction, signal.expiry_seconds,
                signal.confidence, signal.comment, signal.entry_time,
                signal.utc_offset, signal.max_martingale, signal.status,
                signal.chat_name,
            )
        cursor = await self.db.execute(sql, params)
        await self.db.commit()
        return cursor.lastrowid  # type: ignore[return-value]

    async def update_signal_status(self, signal_id: int, status: str) -> None:
        await self.db.execute(
            "UPDATE signals SET status = ? WHERE id = ?",
            (status, signal_id),
        )
        await self.db.commit()

    async def save_trade(self, trade: TradeRecord) -> int:
        if trade.executed_at:
            sql = """INSERT INTO trades
                     (signal_id, amount, demo, simulated, level, success,
                      win, profit, order_id, error, executed_at)
                     VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"""
            params = (
                trade.signal_id, trade.amount, int(trade.demo),
                int(trade.simulated), trade.level, int(trade.success),
                int(trade.win) if trade.win is not None else None,
                trade.profit, trade.order_id, trade.error, trade.executed_at,
            )
        else:
            sql = """INSERT INTO trades
                     (signal_id, amount, demo, simulated, level, success,
                      win, profit, order_id, error)
                     VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"""
            params = (
                trade.signal_id, trade.amount, int(trade.demo),
                int(trade.simulated), trade.level, int(trade.success),
                int(trade.win) if trade.win is not None else None,
                trade.profit, trade.order_id, trade.error,
            )
        cursor = await self.db.execute(sql, params)
        await self.db.commit()
        return cursor.lastrowid  # type: ignore[return-value]

    async def save_pending_op(self, op: PendingOpRecord) -> int:
        sql = """INSERT INTO pending_ops
                 (signal_id, asset, direction, expiry_seconds, amount, demo,
                  chat_name, status, current_level, max_level, open_time_utc)
                 VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"""
        cursor = await self.db.execute(sql, (
            op.signal_id, op.asset, op.direction, op.expiry_seconds,
            op.amount, int(op.demo), op.chat_name, op.status,
            op.current_level, op.max_level, op.open_time_utc,
        ))
        await self.db.commit()
        return cursor.lastrowid  # type: ignore[return-value]

    async def update_pending_op(self, op_id: int, status: str, current_level: int = 0) -> None:
        await self.db.execute(
            "UPDATE pending_ops SET status = ?, current_level = ?, updated_at = datetime('now') WHERE id = ?",
            (status, current_level, op_id),
        )
        await self.db.commit()

    async def delete_pending_op(self, op_id: int) -> None:
        await self.db.execute("DELETE FROM pending_ops WHERE id = ?", (op_id,))
        await self.db.commit()

    async def cleanup_orphaned_ops(self) -> int:
        """Mark stale pending_ops as 'orphaned' and remove them. Returns count cleaned."""
        cursor = await self.db.execute(
            "SELECT COUNT(*) FROM pending_ops WHERE status IN ('waiting', 'executing', 'martingale_1', 'martingale_2', 'martingale_3')"
        )
        row = await cursor.fetchone()
        count = row[0] if row else 0
        if count > 0:
            await self.db.execute(
                "DELETE FROM pending_ops WHERE status IN ('waiting', 'executing', 'martingale_1', 'martingale_2', 'martingale_3')"
            )
            await self.db.commit()
        return count

    async def save_balance_snapshot(self, balance: float, demo: bool) -> int:
        cursor = await self.db.execute(
            "INSERT INTO balance_snapshots (balance, demo) VALUES (?, ?)",
            (balance, int(demo)),
        )
        await self.db.commit()
        return cursor.lastrowid  # type: ignore[return-value]
