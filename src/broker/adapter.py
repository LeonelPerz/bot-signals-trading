"""Interfaz del adaptador de broker (Quotex o simulación) — async."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ia_signals.types import SignalPayload


@dataclass
class PlaceOrderResult:
    """Resultado de una orden enviada al broker."""

    success: bool
    order_id: str | None = None
    error: str | None = None
    win: bool | None = None
    profit: float | None = None


class IBrokerAdapter(ABC):
    """Adaptador async para ejecutar órdenes en el broker."""

    @abstractmethod
    async def connect(self) -> None:
        """Establecer conexión con el broker."""
        ...

    @abstractmethod
    async def disconnect(self) -> None:
        """Cerrar conexión limpiamente."""
        ...

    @abstractmethod
    async def get_balance(self) -> float:
        """Devuelve el balance disponible."""
        ...

    @abstractmethod
    async def place_order(
        self,
        signal: "SignalPayload",
        amount: float,
        demo: bool,
    ) -> PlaceOrderResult:
        """Abre una operación con la señal y monto dados."""
        ...

    @abstractmethod
    async def place_pending_order(
        self,
        signal: "SignalPayload",
        amount: float,
        demo: bool,
        open_time_utc: str,
    ) -> PlaceOrderResult:
        """Programa una operación para que abra a open_time_utc (ISO format)."""
        ...
