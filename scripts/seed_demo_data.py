"""Siembra datos de demostración en signals.db para verificar el dashboard."""
import asyncio
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from persistence.store import SignalStore
from persistence.models import SignalRecord, TradeRecord

ASSETS = ["EUR/USD", "GBP/JPY", "USD/JPY", "AUD/USD", "BTC/USD"]
STATUSES = ["executed", "executed", "executed", "discarded_confidence", "expired", "invalid"]
DATES = [f"2026-03-{d:02d} {h:02d}:{m:02d}:00" for d in range(7, 14) for h in range(9, 18) for m in (0, 30)]


async def main():
    store = SignalStore("signals.db")
    await store.init_db()
    session_id = await store.start_session(initial_balance=1000.0)

    random.seed(42)
    for i, ts in enumerate(random.sample(DATES, min(60, len(DATES)))):
        asset = random.choice(ASSETS)
        direction = random.choice(["call", "put"])
        confidence = round(random.uniform(0.4, 0.98), 2)
        status = random.choice(STATUSES)

        sig = SignalRecord(
            session_id=session_id,
            source_chat_id=-100123456,
            raw_text=f"🔥 {asset} {direction.upper()} M5\nConfianza: {confidence}\nMartingala: 1",
            asset=asset,
            direction=direction,
            expiry_seconds=random.choice([60, 120, 300]),
            confidence=confidence,
            entry_time=ts.split(" ")[1][:5],
            max_martingale=random.randint(0, 2),
            status=status,
            created_at=ts,
        )
        sid = await store.save_signal(sig)

        if status == "executed":
            amount = 10.0
            levels = sig.max_martingale
            for level in range(levels + 1):
                win = random.random() < 0.6 if level < levels else random.random() < 0.55
                profit = round(amount * 0.8, 2) if win else round(-amount, 2)
                trade_ts = ts[:17] + f"{int(ts[17:19]) + level * 2:02d}"

                await store.save_trade(TradeRecord(
                    signal_id=sid,
                    amount=amount,
                    demo=True,
                    level=level,
                    success=True,
                    win=win,
                    profit=profit,
                    order_id=f"demo-{sid}-{level}",
                    executed_at=trade_ts,
                ))
                if win:
                    break
                amount *= 2

    await store.end_session(session_id)
    await store.close()

    print(f"✓ Datos de demo sembrados en signals.db ({i+1} señales)")


if __name__ == "__main__":
    asyncio.run(main())
