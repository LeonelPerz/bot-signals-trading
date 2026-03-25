"""Funciones de consulta y estadísticas sobre la base de señales."""
from __future__ import annotations

from typing import Any

import aiosqlite

from .models import SignalRecord, TradeRecord


def _row_to_signal(row: aiosqlite.Row) -> SignalRecord:
    chat_name = None
    try:
        chat_name = row["chat_name"]
    except (IndexError, KeyError):
        pass
    return SignalRecord(
        id=row["id"],
        session_id=row["session_id"],
        source_chat_id=row["source_chat_id"],
        raw_text=row["raw_text"],
        asset=row["asset"],
        direction=row["direction"],
        expiry_seconds=row["expiry_seconds"],
        confidence=row["confidence"],
        comment=row["comment"],
        entry_time=row["entry_time"],
        utc_offset=row["utc_offset"],
        max_martingale=row["max_martingale"],
        status=row["status"],
        created_at=row["created_at"],
        chat_name=chat_name,
    )


def _row_to_trade(row: aiosqlite.Row) -> TradeRecord:
    return TradeRecord(
        id=row["id"],
        signal_id=row["signal_id"],
        amount=row["amount"],
        demo=bool(row["demo"]),
        simulated=bool(row["simulated"]),
        level=row["level"],
        success=bool(row["success"]),
        win=bool(row["win"]) if row["win"] is not None else None,
        profit=row["profit"],
        order_id=row["order_id"],
        error=row["error"],
        executed_at=row["executed_at"],
    )


async def list_signals(
    db: aiosqlite.Connection,
    *,
    page: int = 1,
    per_page: int = 50,
    date_from: str | None = None,
    date_to: str | None = None,
    asset: str | None = None,
    direction: str | None = None,
    status: str | None = None,
) -> tuple[list[dict[str, Any]], int]:
    conditions: list[str] = []
    params: list[Any] = []

    if date_from:
        conditions.append("s.created_at >= ?")
        params.append(date_from)
    if date_to:
        conditions.append("s.created_at <= ?")
        params.append(date_to)
    if asset:
        conditions.append("s.asset = ?")
        params.append(asset)
    if direction:
        conditions.append("s.direction = ?")
        params.append(direction)
    if status:
        conditions.append("s.status = ?")
        params.append(status)

    where = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    count_row = await db.execute_fetchall(
        f"SELECT COUNT(*) as cnt FROM signals s {where}", params
    )
    total = count_row[0][0] if count_row else 0

    offset = (page - 1) * per_page
    rows = await db.execute_fetchall(
        f"""SELECT s.*,
                ts.trades_count,
                ts.total_profit,
                ts.final_win,
                bs.balance AS balance_after
            FROM signals s
            LEFT JOIN (
                SELECT signal_id,
                       COUNT(*) AS trades_count,
                       COALESCE(SUM(profit), 0) AS total_profit,
                       (SELECT t2.win FROM trades t2
                        WHERE t2.signal_id = t.signal_id
                        ORDER BY t2.level DESC, t2.id DESC LIMIT 1) AS final_win
                FROM trades t
                GROUP BY signal_id
            ) ts ON ts.signal_id = s.id
            LEFT JOIN (
                SELECT b1.balance, b1.captured_at,
                       (SELECT s2.id FROM signals s2
                        WHERE s2.created_at <= b1.captured_at
                        ORDER BY s2.created_at DESC LIMIT 1) AS nearest_signal_id
                FROM balance_snapshots b1
                WHERE b1.id IN (
                    SELECT MAX(b2.id) FROM balance_snapshots b2
                    GROUP BY (SELECT s3.id FROM signals s3
                              WHERE s3.created_at <= b2.captured_at
                              ORDER BY s3.created_at DESC LIMIT 1)
                )
            ) bs ON bs.nearest_signal_id = s.id
            {where}
            ORDER BY s.created_at DESC
            LIMIT ? OFFSET ?""",
        [*params, per_page, offset],
    )

    results = []
    for r in rows:
        sig = _row_to_signal(r)
        final_win = r["final_win"]
        if final_win is None:
            result_str = None
        elif final_win == 1:
            result_str = "WIN"
        else:
            result_str = "LOSS"
        results.append({
            **sig.__dict__,
            "result": result_str,
            "total_profit": r["total_profit"],
            "trades_count": r["trades_count"] or 0,
            "balance_after": r["balance_after"],
        })
    return results, total


async def get_signal_detail(
    db: aiosqlite.Connection, signal_id: int
) -> SignalRecord | None:
    rows = await db.execute_fetchall(
        "SELECT * FROM signals WHERE id = ?", (signal_id,)
    )
    if not rows:
        return None
    return _row_to_signal(rows[0])


async def get_signal_trades(
    db: aiosqlite.Connection, signal_id: int
) -> list[TradeRecord]:
    rows = await db.execute_fetchall(
        "SELECT * FROM trades WHERE signal_id = ? ORDER BY level ASC",
        (signal_id,),
    )
    return [_row_to_trade(r) for r in rows]


async def list_trades(
    db: aiosqlite.Connection,
    *,
    page: int = 1,
    per_page: int = 50,
    date_from: str | None = None,
    date_to: str | None = None,
    asset: str | None = None,
    win: bool | None = None,
    demo: bool | None = None,
) -> tuple[list[TradeRecord], int]:
    conditions: list[str] = []
    params: list[Any] = []

    if date_from:
        conditions.append("t.executed_at >= ?")
        params.append(date_from)
    if date_to:
        conditions.append("t.executed_at <= ?")
        params.append(date_to)
    if asset:
        conditions.append("s.asset = ?")
        params.append(asset)
    if win is not None:
        conditions.append("t.win = ?")
        params.append(int(win))
    if demo is not None:
        conditions.append("t.demo = ?")
        params.append(int(demo))

    where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    join = "JOIN signals s ON t.signal_id = s.id" if asset else ""

    count_row = await db.execute_fetchall(
        f"SELECT COUNT(*) FROM trades t {join} {where}", params
    )
    total = count_row[0][0] if count_row else 0

    if not join:
        join = "JOIN signals s ON t.signal_id = s.id"
    offset = (page - 1) * per_page
    rows = await db.execute_fetchall(
        f"SELECT t.* FROM trades t {join} {where} ORDER BY t.executed_at DESC LIMIT ? OFFSET ?",
        [*params, per_page, offset],
    )
    return [_row_to_trade(r) for r in rows], total


async def get_summary_stats(
    db: aiosqlite.Connection,
    *,
    date_from: str | None = None,
    date_to: str | None = None,
    asset: str | None = None,
) -> dict[str, Any]:
    sig_conds: list[str] = []
    sig_params: list[Any] = []
    trade_conds: list[str] = []
    trade_params: list[Any] = []

    if date_from:
        sig_conds.append("created_at >= ?")
        sig_params.append(date_from)
        trade_conds.append("t.executed_at >= ?")
        trade_params.append(date_from)
    if date_to:
        sig_conds.append("created_at <= ?")
        sig_params.append(date_to)
        trade_conds.append("t.executed_at <= ?")
        trade_params.append(date_to)
    if asset:
        sig_conds.append("asset = ?")
        sig_params.append(asset)
        trade_conds.append("s.asset = ?")
        trade_params.append(asset)

    sig_where = f"WHERE {' AND '.join(sig_conds)}" if sig_conds else ""
    trade_join = "JOIN signals s ON t.signal_id = s.id" if asset else ""
    trade_where = f"WHERE {' AND '.join(trade_conds)}" if trade_conds else ""

    # Signals by status
    status_rows = await db.execute_fetchall(
        f"SELECT status, COUNT(*) as cnt FROM signals {sig_where} GROUP BY status",
        sig_params,
    )
    signals_by_status: dict[str, int] = {}
    total_signals = 0
    total_executed = 0
    for r in status_rows:
        signals_by_status[r[0]] = r[1]
        total_signals += r[1]
        if r[0] == "executed":
            total_executed = r[1]

    # Trade aggregates
    agg_rows = await db.execute_fetchall(
        f"""SELECT
                COUNT(*) as total_trades,
                COALESCE(SUM(CASE WHEN t.win = 1 THEN 1 ELSE 0 END), 0) as wins,
                COALESCE(SUM(CASE WHEN t.win = 0 THEN 1 ELSE 0 END), 0) as losses,
                COALESCE(SUM(t.amount), 0) as total_invested,
                COALESCE(SUM(t.profit), 0) as total_profit
            FROM trades t {trade_join} {trade_where}""",
        trade_params,
    )
    row = agg_rows[0]
    total_trades = row[0]
    wins = row[1]
    losses = row[2]
    total_invested = row[3]
    total_profit = row[4]

    decided = wins + losses
    win_rate = (wins / decided * 100) if decided > 0 else 0.0
    roi = (total_profit / total_invested * 100) if total_invested > 0 else 0.0
    avg_profit = (total_profit / total_trades) if total_trades > 0 else 0.0

    # Streaks
    best_streak, worst_streak = await _calc_streaks(
        db, trade_join, trade_where, trade_params
    )

    return {
        "total_signals": total_signals,
        "total_executed": total_executed,
        "total_trades": total_trades,
        "wins": wins,
        "losses": losses,
        "win_rate": round(win_rate, 2),
        "total_invested": round(total_invested, 2),
        "total_profit": round(total_profit, 2),
        "roi": round(roi, 2),
        "avg_profit_per_trade": round(avg_profit, 2),
        "best_streak": best_streak,
        "worst_streak": worst_streak,
        "signals_by_status": signals_by_status,
    }


async def _calc_streaks(
    db: aiosqlite.Connection,
    join: str,
    where: str,
    params: list[Any],
) -> tuple[int, int]:
    rows = await db.execute_fetchall(
        f"SELECT t.win FROM trades t {join} {where} ORDER BY t.executed_at ASC",
        params,
    )
    best_win = 0
    worst_loss = 0
    current_win = 0
    current_loss = 0
    for r in rows:
        if r[0] is None:
            continue
        if r[0] == 1:
            current_win += 1
            current_loss = 0
            best_win = max(best_win, current_win)
        else:
            current_loss += 1
            current_win = 0
            worst_loss = max(worst_loss, current_loss)
    return best_win, worst_loss


async def get_daily_stats(
    db: aiosqlite.Connection,
    *,
    date_from: str | None = None,
    date_to: str | None = None,
) -> list[dict[str, Any]]:
    conditions: list[str] = []
    params: list[Any] = []
    if date_from:
        conditions.append("t.executed_at >= ?")
        params.append(date_from)
    if date_to:
        conditions.append("t.executed_at <= ?")
        params.append(date_to)
    where = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    rows = await db.execute_fetchall(
        f"""SELECT
                date(t.executed_at) as day,
                COUNT(DISTINCT t.signal_id) as signals,
                COUNT(*) as trades,
                SUM(CASE WHEN t.win = 1 THEN 1 ELSE 0 END) as wins,
                SUM(CASE WHEN t.win = 0 THEN 1 ELSE 0 END) as losses,
                SUM(t.amount) as invested,
                COALESCE(SUM(t.profit), 0) as profit
            FROM trades t {where}
            GROUP BY day ORDER BY day ASC""",
        params,
    )
    result = []
    for r in rows:
        decided = r[3] + r[4]
        wr = (r[3] / decided * 100) if decided > 0 else 0.0
        invested = r[5] or 0
        roi = (r[6] / invested * 100) if invested > 0 else 0.0
        result.append({
            "date": r[0],
            "signals": r[1],
            "trades": r[2],
            "wins": r[3],
            "losses": r[4],
            "win_rate": round(wr, 2),
            "profit": round(r[6], 2),
            "invested": round(invested, 2),
            "roi": round(roi, 2),
        })
    return result


async def get_asset_stats(
    db: aiosqlite.Connection,
    *,
    date_from: str | None = None,
    date_to: str | None = None,
) -> list[dict[str, Any]]:
    conditions: list[str] = []
    params: list[Any] = []
    if date_from:
        conditions.append("t.executed_at >= ?")
        params.append(date_from)
    if date_to:
        conditions.append("t.executed_at <= ?")
        params.append(date_to)
    where = f"AND {' AND '.join(conditions)}" if conditions else ""

    rows = await db.execute_fetchall(
        f"""SELECT
                s.asset,
                COUNT(*) as total_trades,
                SUM(CASE WHEN t.win = 1 THEN 1 ELSE 0 END) as wins,
                SUM(CASE WHEN t.win = 0 THEN 1 ELSE 0 END) as losses,
                SUM(t.amount) as total_invested,
                COALESCE(SUM(t.profit), 0) as total_profit
            FROM trades t
            JOIN signals s ON t.signal_id = s.id
            WHERE 1=1 {where}
            GROUP BY s.asset ORDER BY total_profit DESC""",
        params,
    )
    result = []
    for r in rows:
        decided = r[2] + r[3]
        wr = (r[2] / decided * 100) if decided > 0 else 0.0
        invested = r[4] or 0
        roi = (r[5] / invested * 100) if invested > 0 else 0.0
        result.append({
            "asset": r[0],
            "total_trades": r[1],
            "wins": r[2],
            "losses": r[3],
            "win_rate": round(wr, 2),
            "total_profit": round(r[5], 2),
            "total_invested": round(invested, 2),
            "roi": round(roi, 2),
        })
    return result


async def get_pending_ops(db: aiosqlite.Connection) -> list[dict[str, Any]]:
    rows = await db.execute_fetchall(
        "SELECT * FROM pending_ops ORDER BY started_at DESC"
    )
    return [dict(r) for r in rows]


async def get_latest_balance(db: aiosqlite.Connection) -> dict[str, Any] | None:
    rows = await db.execute_fetchall(
        "SELECT * FROM balance_snapshots ORDER BY id DESC LIMIT 1"
    )
    if not rows:
        return None
    return dict(rows[0])


async def get_balance_history(
    db: aiosqlite.Connection,
    *,
    limit: int = 200,
) -> list[dict[str, Any]]:
    rows = await db.execute_fetchall(
        "SELECT * FROM balance_snapshots ORDER BY id DESC LIMIT ?",
        (limit,),
    )
    return [dict(r) for r in reversed(rows)]


async def get_group_stats(
    db: aiosqlite.Connection,
    *,
    date_from: str | None = None,
    date_to: str | None = None,
) -> list[dict[str, Any]]:
    conditions: list[str] = []
    params: list[Any] = []
    if date_from:
        conditions.append("t.executed_at >= ?")
        params.append(date_from)
    if date_to:
        conditions.append("t.executed_at <= ?")
        params.append(date_to)
    where = f"AND {' AND '.join(conditions)}" if conditions else ""

    rows = await db.execute_fetchall(
        f"""SELECT
                COALESCE(s.chat_name, CAST(s.source_chat_id AS TEXT)) as group_name,
                s.source_chat_id,
                COUNT(*) as total_trades,
                SUM(CASE WHEN t.win = 1 THEN 1 ELSE 0 END) as wins,
                SUM(CASE WHEN t.win = 0 THEN 1 ELSE 0 END) as losses,
                SUM(t.amount) as total_invested,
                COALESCE(SUM(t.profit), 0) as total_profit
            FROM trades t
            JOIN signals s ON t.signal_id = s.id
            WHERE 1=1 {where}
            GROUP BY COALESCE(s.chat_name, CAST(s.source_chat_id AS TEXT))
            ORDER BY total_profit DESC""",
        params,
    )
    result = []
    for r in rows:
        decided = r[3] + r[4]
        wr = (r[3] / decided * 100) if decided > 0 else 0.0
        invested = r[5] or 0
        roi = (r[6] / invested * 100) if invested > 0 else 0.0
        result.append({
            "group_name": r[0],
            "source_chat_id": r[1],
            "total_trades": r[2],
            "wins": r[3],
            "losses": r[4],
            "win_rate": round(wr, 2),
            "total_profit": round(r[6], 2),
            "total_invested": round(invested, 2),
            "roi": round(roi, 2),
        })
    return result
