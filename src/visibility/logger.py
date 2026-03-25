"""Logger estructurado (sin credenciales)."""
import logging
from typing import Any, Optional

logger = logging.getLogger("bot_signals")


def log_telegram_connected() -> None:
    logger.info("Conexión Telegram activa")


def log_message_received(origin_chat_id: int) -> None:
    logger.info("Mensaje recibido origin_chat_id=%s", origin_chat_id)


def log_ia_result(is_signal: bool, params: Optional[dict[str, Any]] = None) -> None:
    if is_signal and params:
        logger.info("IA: señal válida params=%s", {k: v for k, v in params.items() if k != "comment"})
    else:
        logger.info("IA: no señal")


def log_decision(reason: str, executed: bool = False, simulated: bool = False) -> None:
    logger.info("Decisión: %s executed=%s simulated=%s", reason, executed, simulated)


def log_operation(
    asset: str,
    direction: str,
    expiry_seconds: int,
    amount: float,
    mode: str,
    success: bool,
    error: Optional[str] = None,
    win: Optional[bool] = None,
    profit: Optional[float] = None,
) -> None:
    logger.info(
        "Operación: asset=%s direction=%s expiry=%ss amount=%s mode=%s success=%s error=%s win=%s profit=%s",
        asset,
        direction,
        expiry_seconds,
        amount,
        mode,
        success,
        error,
        win,
        profit,
    )
