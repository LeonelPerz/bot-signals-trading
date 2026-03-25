"""Adaptador que no llama al broker; solo registra y actualiza métricas como simuladas."""
from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Optional

from .adapter import IBrokerAdapter, PlaceOrderResult

if TYPE_CHECKING:
    from ia_signals.types import SignalPayload

logger = logging.getLogger(__name__)


class SimAdapter(IBrokerAdapter):
    """No ejecuta órdenes en Quotex; solo log y métricas como 'simulada'."""

    def __init__(self, initial_balance: float = 0.0, metrics: Optional[object] = None):
        self._balance = initial_balance
        self._metrics = metrics

    async def connect(self) -> None:
        logger.info("SimAdapter: connect (no-op)")

    async def disconnect(self) -> None:
        logger.info("SimAdapter: disconnect (no-op)")

    async def get_balance(self) -> float:
        return self._balance

    async def place_order(
        self,
        signal: "SignalPayload",
        amount: float,
        demo: bool,
    ) -> PlaceOrderResult:
        logger.info(
            "would place order: asset=%s direction=%s expiry_seconds=%s amount=%s demo=%s",
            signal.asset,
            signal.direction,
            signal.expiry_seconds,
            amount,
            demo,
        )
        if self._metrics and hasattr(self._metrics, "record_operation"):
            self._metrics.record_operation(demo=True, simulated=True, success=True)
        return PlaceOrderResult(success=True, order_id="simulated", win=None, profit=None)

    async def place_pending_order(
        self,
        signal: "SignalPayload",
        amount: float,
        demo: bool,
        open_time_utc: str,
    ) -> PlaceOrderResult:
        logger.info(
            "would schedule pending order: asset=%s direction=%s expiry=%s amount=%s open_time=%s",
            signal.asset, signal.direction, signal.expiry_seconds, amount, open_time_utc,
        )
        if self._metrics and hasattr(self._metrics, "record_operation"):
            self._metrics.record_operation(demo=True, simulated=True, success=True)
        return PlaceOrderResult(success=True, order_id="simulated_pending", win=None, profit=None)
