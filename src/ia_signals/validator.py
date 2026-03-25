"""Valida el payload de señal (campos obligatorios y rangos)."""
from .types import SignalPayload


def validate_signal(signal: SignalPayload) -> str | None:
    """
    Valida el payload. Devuelve None si es válido, o un mensaje de error (str) si no.
    """
    if not (signal.asset and signal.asset.strip()):
        return "asset obligatorio o vacío"
    if signal.direction not in ("call", "put"):
        return f"direction debe ser 'call' o 'put'; recibido: {signal.direction!r}"
    if signal.expiry_seconds <= 0:
        return f"expiry_seconds debe ser > 0; recibido: {signal.expiry_seconds}"
    if not (0 <= signal.confidence <= 1):
        return f"confidence debe estar en [0, 1]; recibido: {signal.confidence}"
    if signal.max_martingale < 0:
        return f"max_martingale debe ser >= 0; recibido: {signal.max_martingale}"
    return None
