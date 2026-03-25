"""Endpoints live: operaciones pendientes y balance."""
from __future__ import annotations

from fastapi import APIRouter, Query, Request

from persistence.queries import get_balance_history, get_latest_balance, get_pending_ops
from api.schemas import BalanceResponse, PendingOpResponse

router = APIRouter(prefix="/api/live", tags=["live"])


@router.get("/pending", response_model=list[PendingOpResponse])
async def pending_ops(request: Request):
    db = request.app.state.db
    rows = await get_pending_ops(db)
    return [PendingOpResponse(**{**r, "demo": bool(r["demo"])}) for r in rows]


@router.get("/balance", response_model=BalanceResponse | None)
async def balance(request: Request):
    db = request.app.state.db
    row = await get_latest_balance(db)
    if not row:
        return None
    return BalanceResponse(
        balance=row["balance"],
        demo=bool(row["demo"]),
        captured_at=row["captured_at"],
    )


@router.get("/balance/history", response_model=list[BalanceResponse])
async def balance_history(
    request: Request,
    limit: int = Query(200, ge=1, le=1000),
):
    db = request.app.state.db
    rows = await get_balance_history(db, limit=limit)
    return [
        BalanceResponse(
            balance=r["balance"],
            demo=bool(r["demo"]),
            captured_at=r["captured_at"],
        )
        for r in rows
    ]
