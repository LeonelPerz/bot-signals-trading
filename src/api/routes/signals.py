"""Endpoints de señales."""
from __future__ import annotations

import math

from fastapi import APIRouter, HTTPException, Query, Request

from persistence.queries import get_signal_detail, get_signal_trades, list_signals
from api.schemas import (
    PaginatedResponse,
    SignalDetailResponse,
    SignalResponse,
    TradeResponse,
)

router = APIRouter(prefix="/api/signals", tags=["signals"])


@router.get("", response_model=PaginatedResponse[SignalResponse])
async def get_signals(
    request: Request,
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=200),
    date_from: str | None = None,
    date_to: str | None = None,
    asset: str | None = None,
    direction: str | None = None,
    status: str | None = None,
):
    db = request.app.state.db
    signals, total = await list_signals(
        db,
        page=page,
        per_page=per_page,
        date_from=date_from,
        date_to=date_to,
        asset=asset,
        direction=direction,
        status=status,
    )
    return PaginatedResponse(
        data=[SignalResponse(**s) for s in signals],
        total=total,
        page=page,
        per_page=per_page,
        total_pages=math.ceil(total / per_page) if total else 0,
    )


@router.get("/{signal_id}", response_model=SignalDetailResponse)
async def get_signal(request: Request, signal_id: int):
    db = request.app.state.db
    signal = await get_signal_detail(db, signal_id)
    if signal is None:
        raise HTTPException(status_code=404, detail="Signal not found")
    trades = await get_signal_trades(db, signal_id)
    return SignalDetailResponse(
        **signal.__dict__,
        trades=[TradeResponse(**t.__dict__) for t in trades],
    )
