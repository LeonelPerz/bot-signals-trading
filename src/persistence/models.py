"""Modelos de datos para persistencia de señales, trades y sesiones."""
from dataclasses import dataclass
from typing import Optional


@dataclass
class SignalRecord:
    """Registro de una señal procesada por el orquestador."""

    id: Optional[int] = None
    session_id: Optional[int] = None
    source_chat_id: int = 0
    raw_text: str = ""
    asset: str = ""
    direction: str = ""
    expiry_seconds: int = 60
    confidence: float = 0.0
    comment: Optional[str] = None
    entry_time: Optional[str] = None
    utc_offset: Optional[int] = None
    max_martingale: int = 0
    status: str = "detected"
    created_at: Optional[str] = None
    chat_name: Optional[str] = None


@dataclass
class TradeRecord:
    """Registro de una operación ejecutada en el broker."""

    id: Optional[int] = None
    signal_id: int = 0
    amount: float = 0.0
    demo: bool = True
    simulated: bool = False
    level: int = 0
    success: bool = False
    win: Optional[bool] = None
    profit: Optional[float] = None
    order_id: Optional[str] = None
    error: Optional[str] = None
    executed_at: Optional[str] = None


@dataclass
class SessionRecord:
    """Registro de una sesión de ejecución del bot."""

    id: Optional[int] = None
    started_at: Optional[str] = None
    ended_at: Optional[str] = None
    initial_balance: Optional[float] = None


@dataclass
class PendingOpRecord:
    """Operación en curso o programada, visible desde el dashboard."""

    id: Optional[int] = None
    signal_id: Optional[int] = None
    asset: str = ""
    direction: str = ""
    expiry_seconds: int = 60
    amount: float = 0.0
    demo: bool = True
    chat_name: Optional[str] = None
    status: str = "waiting"
    current_level: int = 0
    max_level: int = 0
    open_time_utc: Optional[str] = None
    started_at: Optional[str] = None
    updated_at: Optional[str] = None


@dataclass
class BalanceSnapshot:
    """Snapshot del balance para exponer al dashboard."""

    id: Optional[int] = None
    balance: float = 0.0
    demo: bool = True
    captured_at: Optional[str] = None
