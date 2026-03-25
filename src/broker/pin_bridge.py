"""Monkey-patch de pyquotex Login.awaiting_pin para permitir PIN interactivo."""
from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from broker.pin_manager import PinManager

logger = logging.getLogger(__name__)

_installed = False
_pin_manager: PinManager | None = None


def install(pin_manager: PinManager) -> None:
    """Aplica monkey-patch a Login.awaiting_pin (idempotente)."""
    global _installed, _pin_manager
    if _installed:
        return

    from pyquotex.http.login import Login

    _pin_manager = pin_manager
    Login.awaiting_pin = _patched_awaiting_pin
    _installed = True
    logger.info("pin_bridge instalado: Login.awaiting_pin parcheado")


async def _patched_awaiting_pin(self, data, input_message):  # noqa: ANN001
    """Reemplazo de Login.awaiting_pin que usa PinManager en vez de input()."""
    logger.info("Quotex solicita PIN: %s", input_message)
    self.headers["Content-Type"] = "application/x-www-form-urlencoded"
    self.headers["Referer"] = f"{self.full_url}/sign-in/modal"
    data["keep_code"] = 1

    _pin_manager.request_pin(input_message)
    code = await _pin_manager.wait_for_pin()

    if code is None:
        _pin_manager.clear()
        raise ConnectionError("PIN de Quotex no recibido (timeout 5 min)")

    if not code.isdigit():
        _pin_manager.clear()
        raise ConnectionError(f"PIN inválido recibido: {code}")

    data["code"] = code
    logger.info("PIN recibido, enviando a Quotex...")

    await asyncio.sleep(1)
    self.send_request(
        method="POST",
        url=f"{self.full_url}/sign-in/modal",
        data=data,
    )
    _pin_manager.clear()
