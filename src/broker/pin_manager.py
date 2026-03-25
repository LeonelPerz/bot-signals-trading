"""Gestión del estado de solicitud de PIN de Quotex vía archivo JSON compartido."""
from __future__ import annotations

import asyncio
import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path

logger = logging.getLogger(__name__)

DEFAULT_PIN_FILE = os.environ.get("PIN_REQUEST_FILE", "/data/pin_request.json")
PIN_TIMEOUT = 300
POLL_INTERVAL = 2


class PinManager:
    """Lee/escribe estado de PIN en un archivo JSON compartido entre servicios."""

    def __init__(self, pin_file: str = DEFAULT_PIN_FILE) -> None:
        self._path = Path(pin_file)

    def _read(self) -> dict:
        if not self._path.exists():
            return {"status": "idle"}
        try:
            return json.loads(self._path.read_text())
        except (json.JSONDecodeError, OSError):
            return {"status": "idle"}

    def _write(self, data: dict) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2))
        tmp.rename(self._path)

    def request_pin(self, message: str) -> None:
        self._write({
            "status": "waiting_for_pin",
            "message": message,
            "requested_at": datetime.now(timezone.utc).isoformat(),
        })
        logger.info("PIN solicitado por Quotex: %s", message)

    def submit_pin(self, code: str) -> bool:
        state = self._read()
        if state.get("status") != "waiting_for_pin":
            return False
        state["status"] = "submitted"
        state["code"] = code
        self._write(state)
        return True

    def get_status(self) -> dict:
        return self._read()

    def clear(self) -> None:
        self._write({"status": "idle"})

    async def wait_for_pin(self, timeout: int | None = None) -> str | None:
        if timeout is None:
            timeout = PIN_TIMEOUT
        elapsed = 0
        while elapsed < timeout:
            state = self._read()
            if state.get("status") == "submitted" and state.get("code"):
                return state["code"]
            await asyncio.sleep(POLL_INTERVAL)
            elapsed += POLL_INTERVAL
        self._write({"status": "expired"})
        logger.warning("PIN expirado después de %ds sin respuesta", timeout)
        return None
