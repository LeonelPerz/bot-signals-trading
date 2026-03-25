"""Orquestador: mensaje → IA → frescura → umbral/balance → broker → martingala → logs."""
from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import TYPE_CHECKING

from config.schema import Config
from ia_signals.client import classify_message
from ia_signals.types import SignalPayload
from ia_signals.validator import validate_signal
from persistence.models import PendingOpRecord, SignalRecord, TradeRecord
from telegram.types import IncomingMessage
from visibility.logger import log_ia_result, log_decision, log_message_received, log_operation
from visibility.metrics import Metrics

if TYPE_CHECKING:
    from broker.adapter import IBrokerAdapter
    from persistence.store import SignalStore

logger = logging.getLogger(__name__)

# region agent log
def _agent_debug_log_path() -> Path:
    """Ruta NDJSON de depuración: env DEBUG_NDJSON_LOG o .cursor/ en la raíz del repo."""
    override = os.environ.get("DEBUG_NDJSON_LOG", "").strip()
    if override:
        return Path(override)
    root = Path(__file__).resolve().parent.parent
    return root / ".cursor" / "debug-34d988.log"


def _agent_debug_log(
    hypothesis_id: str,
    location: str,
    message: str,
    data: dict,
    run_id: str = "pre",
) -> None:
    log_path = _agent_debug_log_path()
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "sessionId": "34d988",
            "runId": run_id,
            "hypothesisId": hypothesis_id,
            "location": location,
            "message": message,
            "data": data,
            "timestamp": int(time.time() * 1000),
        }
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(payload, ensure_ascii=False) + "\n")
    except OSError:
        pass


# endregion

MAX_SIGNAL_AGE_MINUTES = 5
MAX_FUTURE_MINUTES = 60


class Orchestrator:
    """Recibe mensajes, llama a la IA, aplica reglas y ejecuta o simula en el broker."""

    def __init__(
        self,
        config: Config,
        broker: "IBrokerAdapter",
        metrics: Metrics,
        store: "SignalStore | None" = None,
        session_id: int | None = None,
    ) -> None:
        self.config = config
        self.broker = broker
        self.metrics = metrics
        self.store = store
        self._session_id = session_id
        self._pending_tasks: set[asyncio.Task] = set()

    async def _update_signal_status(self, signal_id: int | None, status: str) -> None:
        if self.store and signal_id is not None:
            await self.store.update_signal_status(signal_id, status)

    @staticmethod
    def _compute_entry_datetime(
        entry_time: str | None,
        utc_offset: int | None,
    ) -> datetime | None:
        """Calcula el datetime UTC de la hora de entrada. None si no hay entry_time."""
        if not entry_time:
            return None
        try:
            hour, minute = map(int, entry_time.split(":"))
            if not (0 <= hour <= 23 and 0 <= minute <= 59):
                return None
        except (ValueError, AttributeError):
            return None

        offset_hours = utc_offset if utc_offset is not None else -3
        signal_tz = timezone(timedelta(hours=offset_hours))
        now = datetime.now(signal_tz)
        entry_local = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        return entry_local.astimezone(timezone.utc)

    def _is_signal_expired(self, signal: SignalPayload) -> bool:
        entry_utc = self._compute_entry_datetime(signal.entry_time, signal.utc_offset)
        if entry_utc is None:
            return False

        now_utc = datetime.now(timezone.utc)
        delta_minutes = (now_utc - entry_utc).total_seconds() / 60

        if delta_minutes > MAX_SIGNAL_AGE_MINUTES:
            return True
        if delta_minutes < -MAX_FUTURE_MINUTES:
            return True
        return False

    def _is_entry_in_future(self, signal: SignalPayload) -> bool:
        entry_utc = self._compute_entry_datetime(signal.entry_time, signal.utc_offset)
        if entry_utc is None:
            return False
        return datetime.now(timezone.utc) < entry_utc

    async def _execute_trade(
        self,
        signal: SignalPayload,
        amount: float,
        demo: bool,
        label: str,
        signal_id: int | None = None,
        level: int = 0,
    ) -> tuple[bool, bool | None, float | None]:
        """Ejecuta un trade y retorna (success, win, profit). Loguea resultado."""
        mode = "simulated" if not self.config.execution_enabled else ("demo" if demo else "real")

        result = await self.broker.place_order(signal, amount, demo)
        self.metrics.record_operation(
            demo=demo,
            simulated=(mode == "simulated"),
            success=result.success,
            error=result.error,
            win=result.win,
            profit=result.profit,
        )
        log_operation(
            signal.asset, signal.direction, signal.expiry_seconds,
            amount, mode, result.success, result.error, result.win, result.profit,
        )
        print(
            f"[{label}] {signal.asset} {signal.direction.upper()} ${amount} mode={mode} "
            f"success={result.success} win={result.win} profit={result.profit}",
            flush=True,
        )

        if self.store and signal_id is not None:
            await self.store.save_trade(TradeRecord(
                signal_id=signal_id,
                amount=amount,
                demo=demo,
                simulated=(mode == "simulated"),
                level=level,
                success=result.success,
                win=result.win,
                profit=result.profit,
                order_id=result.order_id,
                error=result.error,
            ))

        return result.success, result.win, result.profit

    async def _persist_signal(self, message: IncomingMessage, signal: SignalPayload, status: str) -> int | None:
        """Persiste señal en la DB si el store está disponible. Retorna signal_id o None."""
        if not self.store:
            return None
        record = SignalRecord(
            session_id=self._session_id,
            source_chat_id=message.origin_chat_id,
            raw_text=message.text,
            asset=signal.asset,
            direction=signal.direction,
            expiry_seconds=signal.expiry_seconds,
            confidence=signal.confidence,
            comment=signal.comment,
            entry_time=signal.entry_time,
            utc_offset=signal.utc_offset,
            max_martingale=signal.max_martingale,
            status=status,
            chat_name=message.chat_name,
        )
        return await self.store.save_signal(record)

    async def _execute_signal_chain(
        self,
        signal: SignalPayload,
        signal_id: int | None,
        amount: float,
        demo: bool,
        martingale_levels: int,
        use_pending: bool,
        open_time_utc: str | None,
        chat_name: str | None = None,
    ) -> None:
        """Ejecuta trade base (pending o inmediato) + cadena de martingala."""
        pending_op_id: int | None = None
        if self.store:
            try:
                balance = await self.broker.get_balance()
                await self.store.save_balance_snapshot(balance, demo)
            except Exception:
                pass
            pending_op_id = await self.store.save_pending_op(PendingOpRecord(
                signal_id=signal_id,
                asset=signal.asset,
                direction=signal.direction,
                expiry_seconds=signal.expiry_seconds,
                amount=amount,
                demo=demo,
                chat_name=chat_name,
                status="waiting" if use_pending else "executing",
                current_level=0,
                max_level=martingale_levels,
                open_time_utc=open_time_utc,
            ))

        if use_pending and open_time_utc:
            entry_utc = self._compute_entry_datetime(signal.entry_time, signal.utc_offset)
            if entry_utc:
                now_utc = datetime.now(timezone.utc)
                wait_secs = (entry_utc - now_utc).total_seconds()
                if wait_secs > 0:
                    print(
                        f"[PENDING] {signal.asset} programado para {signal.entry_time} "
                        f"(en {wait_secs:.0f}s)",
                        flush=True,
                    )

            if self.store and pending_op_id:
                await self.store.update_pending_op(pending_op_id, "executing")

            result = await self.broker.place_pending_order(signal, amount, demo, open_time_utc)
            self.metrics.record_operation(
                demo=demo,
                simulated=(not self.config.execution_enabled),
                success=result.success,
                error=result.error,
                win=result.win,
                profit=result.profit,
            )
            log_operation(
                signal.asset, signal.direction, signal.expiry_seconds,
                amount, "pending", result.success, result.error, result.win, result.profit,
            )
            print(
                f"[OP-PENDING] {signal.asset} {signal.direction.upper()} ${amount} "
                f"success={result.success} win={result.win} profit={result.profit}",
                flush=True,
            )

            if self.store and signal_id is not None:
                from persistence.models import TradeRecord
                await self.store.save_trade(TradeRecord(
                    signal_id=signal_id,
                    amount=amount,
                    demo=demo,
                    simulated=(not self.config.execution_enabled),
                    level=0,
                    success=result.success,
                    win=result.win,
                    profit=result.profit,
                    order_id=result.order_id,
                    error=result.error,
                ))

            if not result.success:
                if self.store and pending_op_id:
                    await self.store.delete_pending_op(pending_op_id)
                return
            success = True
            win = result.win
        else:
            if self.store and pending_op_id:
                await self.store.update_pending_op(pending_op_id, "executing")
            success, win, _ = await self._execute_trade(signal, amount, demo, "OP", signal_id, 0)
            if not success:
                # Orden falló (broker/red): no aplicar martingala
                if self.store and pending_op_id:
                    await self.store.delete_pending_op(pending_op_id)
                return

        level = 0
        # Martingala solo cuando la orden se colocó (success) y no ganamos (win no es True).
        # Si win es None (timeout/error al obtener resultado), tratamos como no ganado y permitimos martingala.
        allow_martingale = success and (win is not True)
        # region agent log
        _agent_debug_log(
            "H3",
            "orchestrator.py:_execute_signal_chain",
            "after_first_leg",
            {
                "use_pending": use_pending,
                "success": success,
                "win": win if win is None else bool(win),
                "allow_martingale": allow_martingale,
                "martingale_levels": martingale_levels,
                "level": level,
            },
        )
        # endregion
        while allow_martingale and level < martingale_levels:
            level += 1
            amount *= 2
            # region agent log
            _agent_debug_log(
                "H3",
                "orchestrator.py:_execute_signal_chain",
                "martingale_iteration",
                {"level": level, "amount": amount, "martingale_levels": martingale_levels},
            )
            # endregion

            if self.store and pending_op_id:
                await self.store.update_pending_op(pending_op_id, f"martingale_{level}", level)

            current_balance = await self.broker.get_balance()
            if current_balance < amount:
                logger.info(
                    "Balance insuficiente para martingala nivel %d (necesario=%.2f, disponible=%.2f)",
                    level, amount, current_balance,
                )
                await self._update_signal_status(signal_id, "balance_insufficient")
                break

            print(
                f"[MARTINGALA {level}/{martingale_levels}] Pérdida, reintentando con ${amount:.2f}",
                flush=True,
            )
            success, win, _ = await self._execute_trade(signal, amount, demo, f"MG{level}", signal_id, level)
            allow_martingale = success and (win is not True)

        if self.store and pending_op_id:
            await self.store.delete_pending_op(pending_op_id)
            try:
                balance = await self.broker.get_balance()
                await self.store.save_balance_snapshot(balance, demo)
            except Exception:
                pass

    def _build_open_time_utc(self, signal: SignalPayload) -> str | None:
        """Construye string ISO UTC para open_pending a partir de entry_time + utc_offset."""
        entry_utc = self._compute_entry_datetime(signal.entry_time, signal.utc_offset)
        if entry_utc is None:
            return None
        return entry_utc.strftime("%Y-%m-%dT%H:%M:%S.000Z")

    async def handle_message(self, message: IncomingMessage) -> None:
        """Procesa un mensaje: IA → frescura → validación → umbral → balance → broker → martingala."""
        log_message_received(message.origin_chat_id)
        print(f"[MSG] chat={message.origin_chat_id} texto={message.text[:80]}...", flush=True)

        response = classify_message(
            self.config.ia_api_url,
            self.config.ia_api_key or None,
            message.text,
        )

        if not response.is_signal or not response.signal:
            self.metrics.record_no_signal()
            log_ia_result(False)
            print("[IA] No es señal — ignorado", flush=True)
            return

        signal = response.signal
        log_ia_result(True, {"asset": signal.asset, "direction": signal.direction, "confidence": signal.confidence})
        print(
            f"[SEÑAL] {signal.asset} {signal.direction.upper()} confianza={signal.confidence:.0%}"
            f" entrada={signal.entry_time} martingala={signal.max_martingale}",
            flush=True,
        )
        # region agent log
        _agent_debug_log(
            "H1",
            "orchestrator.py:handle_message",
            "signal_after_ia",
            {
                "asset": signal.asset,
                "direction": signal.direction,
                "expiry_seconds": signal.expiry_seconds,
                "confidence": signal.confidence,
                "entry_time": signal.entry_time,
                "utc_offset": signal.utc_offset,
                "max_martingale_raw": signal.max_martingale,
            },
        )
        # endregion

        signal_id = await self._persist_signal(message, signal, "detected")

        if self._is_signal_expired(signal):
            print(
                f"[EXPIRADA] Señal de {signal.entry_time} descartada (más de {MAX_SIGNAL_AGE_MINUTES}min)",
                flush=True,
            )
            log_decision("señal expirada", executed=False)
            self.metrics.record_discarded_confidence()
            await self._update_signal_status(signal_id, "expired")
            # region agent log
            _agent_debug_log(
                "H4",
                "orchestrator.py:handle_message",
                "exit_expired",
                {"entry_time": signal.entry_time, "utc_offset": signal.utc_offset},
            )
            # endregion
            return

        err = validate_signal(signal)
        if err:
            logger.warning("Señal inválida: %s", err)
            self.metrics.record_error(err)
            await self._update_signal_status(signal_id, "invalid")
            # region agent log
            _agent_debug_log(
                "H4",
                "orchestrator.py:handle_message",
                "exit_invalid",
                {"error": err, "expiry_seconds": signal.expiry_seconds},
            )
            # endregion
            return

        self.metrics.record_signal()

        if signal.confidence < self.config.confidence_threshold:
            self.metrics.record_discarded_confidence()
            log_decision("descartada por confianza", executed=False)
            await self._update_signal_status(signal_id, "discarded_confidence")
            # region agent log
            _agent_debug_log(
                "H4",
                "orchestrator.py:handle_message",
                "exit_low_confidence",
                {
                    "confidence": signal.confidence,
                    "threshold": self.config.confidence_threshold,
                },
            )
            # endregion
            return

        balance = await self.broker.get_balance()
        martingale_levels = max(0, signal.max_martingale)
        total_needed = self.config.trade_amount * (2 ** (martingale_levels + 1) - 1)
        if balance < total_needed:
            if balance < self.config.trade_amount:
                self.metrics.record_balance_insufficient()
                log_decision("balance insuficiente", executed=False)
                await self._update_signal_status(signal_id, "balance_insufficient")
                # region agent log
                _agent_debug_log(
                    "H2",
                    "orchestrator.py:handle_message",
                    "exit_balance_trade",
                    {"balance": balance, "trade_amount": self.config.trade_amount},
                )
                # endregion
                return
            martingale_levels = 0
            logger.info("Balance insuficiente para martingala completa, ejecutando sin martingala")

        # region agent log
        _agent_debug_log(
            "H2",
            "orchestrator.py:handle_message",
            "execution_plan",
            {
                "balance": balance,
                "martingale_levels_effective": martingale_levels,
                "max_martingale_ia": signal.max_martingale,
                "total_needed": total_needed,
                "trade_amount": self.config.trade_amount,
                "use_pending": self._is_entry_in_future(signal),
            },
        )
        # endregion

        await self._update_signal_status(signal_id, "executed")

        demo = self.config.demo_only
        amount = self.config.trade_amount

        use_pending = self._is_entry_in_future(signal)
        open_time_utc = self._build_open_time_utc(signal) if use_pending else None

        chat_name = message.chat_name

        if use_pending:
            task = asyncio.create_task(
                self._execute_signal_chain(
                    signal, signal_id, amount, demo,
                    martingale_levels, True, open_time_utc, chat_name,
                ),
                name=f"signal-{signal.asset}-{signal.entry_time}",
            )
            self._pending_tasks.add(task)
            task.add_done_callback(self._pending_tasks.discard)
            print(
                f"[PROGRAMADA] {signal.asset} {signal.direction.upper()} ${amount} "
                f"para {signal.entry_time} (pending)",
                flush=True,
            )
        else:
            await self._execute_signal_chain(
                signal, signal_id, amount, demo,
                martingale_levels, False, None, chat_name,
            )
