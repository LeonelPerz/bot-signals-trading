"""Endpoints de trades."""
from __future__ import annotations

import math

from fastapi import APIRouter, Query, Request

from persistence.queries import list_trades
from api.schemas import PaginatedResponse, TradeResponse

router = APIRouter(prefix="/api/trades", tags=["trades"])


@router.get("", response_model=PaginatedResponse[TradeResponse])
async def get_trades(
    request: Request,
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=200),
    date_from: str | None = None,
    date_to: str | None = None,
    asset: str | None = None,
    win: bool | None = None,
    demo: bool | None = None,
):
    db = request.app.state.db
    trades, total = await list_trades(
        db,
        page=page,
        per_page=per_page,
        date_from=date_from,
        date_to=date_to,
        asset=asset,
        win=win,
        demo=demo,
    )
    return PaginatedResponse(
        data=[TradeResponse(**t.__dict__) for t in trades],
        total=total,
        page=page,
        per_page=per_page,
        total_pages=math.ceil(total / per_page) if total else 0,
    )
