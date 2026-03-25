"""Cliente HTTP al servicio de IA para clasificación de señales."""
import logging
from typing import Optional

import httpx

from .types import IAResponse, SignalPayload

logger = logging.getLogger(__name__)


def _normalize_expiry(data: dict) -> int:
    """Convierte expiry en segundos si viene como '5m', 300, etc."""
    expiry = data.get("expiry_seconds") or data.get("expiry")
    if expiry is None:
        return 0
    if isinstance(expiry, (int, float)):
        return int(expiry)
    s = str(expiry).strip().lower()
    if s.endswith("m"):
        return int(float(s[:-1]) * 60)
    if s.endswith("s"):
        return int(float(s[:-1]))
    try:
        return int(float(s))
    except (ValueError, TypeError):
        return 0


def classify_message(api_url: str, api_key: Optional[str], text: str) -> IAResponse:
    """
    Envía el texto al servicio de IA y devuelve la respuesta estructurada.
    En timeout o error HTTP devuelve is_signal=False (no ejecutar).
    """
    headers: dict = {}
    if api_key:
        headers["Authorization"] = "Bearer " + api_key
        headers["X-API-Key"] = api_key

    try:
        with httpx.Client(timeout=30.0) as client:
            r = client.post(api_url, json={"text": text}, headers=headers or None)
            r.raise_for_status()
            data = r.json()
    except (httpx.HTTPError, ValueError) as e:
        logger.warning("IA no disponible o respuesta inválida: %s", e)
        return IAResponse(is_signal=False)

    is_signal = data.get("is_signal") or data.get("isSignal", False)
    if not is_signal:
        return IAResponse(is_signal=False)

    raw = data.get("signal") or data
    if not raw or not isinstance(raw, dict):
        return IAResponse(is_signal=False)

    expiry_seconds = _normalize_expiry(raw)
    direction = (raw.get("direction") or "").strip().lower()
    if direction not in ("call", "put"):
        return IAResponse(is_signal=False)

    try:
        utc_offset_raw = raw.get("utc_offset")
        signal = SignalPayload(
            asset=(raw.get("asset") or "").strip(),
            direction=direction,
            expiry_seconds=expiry_seconds,
            confidence=float(raw.get("confidence", 0)),
            comment=raw.get("comment"),
            entry_time=raw.get("entry_time"),
            utc_offset=int(utc_offset_raw) if utc_offset_raw is not None else None,
            max_martingale=int(raw.get("max_martingale", 0)),
        )
    except (TypeError, ValueError):
        return IAResponse(is_signal=False)

    return IAResponse(is_signal=True, signal=signal)
