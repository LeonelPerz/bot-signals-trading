"""Tipos para respuesta del servicio de IA (señal estructurada)."""
from dataclasses import dataclass
from typing import Literal, Optional


@dataclass
class SignalPayload:
    """Payload de una señal válida extraída por la IA."""

    asset: str
    direction: Literal["call", "put"]
    expiry_seconds: int
    confidence: float  # 0..1
    comment: Optional[str] = None
    entry_time: Optional[str] = None  # "HH:MM" extraída del mensaje
    utc_offset: Optional[int] = None  # offset en horas, ej: -3
    max_martingale: int = 0  # 0 = sin martingala, 1 = 1 reintento, etc.


@dataclass
class IAResponse:
    """Respuesta del servicio de clasificación de señales."""

    is_signal: bool
    signal: Optional[SignalPayload] = None  # presente y validado solo si is_signal
