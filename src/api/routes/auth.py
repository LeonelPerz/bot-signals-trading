"""Endpoints de autenticación: estado de PIN y envío de código."""
from __future__ import annotations

from fastapi import APIRouter

from api.schemas import AuthStatusResponse, PinSubmitRequest, PinSubmitResponse
from broker.pin_manager import PinManager

router = APIRouter(prefix="/api/auth", tags=["auth"])

_pin_manager = PinManager()


@router.get("/status", response_model=AuthStatusResponse)
async def auth_status():
    state = _pin_manager.get_status()
    return AuthStatusResponse(
        status=state.get("status", "idle"),
        message=state.get("message"),
        requested_at=state.get("requested_at"),
    )


@router.post("/pin", response_model=PinSubmitResponse)
async def submit_pin(body: PinSubmitRequest):
    code = body.code.strip()
    if not code.isdigit() or len(code) < 4:
        return PinSubmitResponse(success=False, error="Código inválido")
    ok = _pin_manager.submit_pin(code)
    if not ok:
        return PinSubmitResponse(success=False, error="No hay PIN pendiente")
    return PinSubmitResponse(success=True)
