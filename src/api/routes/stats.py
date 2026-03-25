"""Endpoints de estadísticas."""
from __future__ import annotations

from fastapi import APIRouter, Request

from persistence.queries import get_asset_stats, get_daily_stats, get_group_stats, get_summary_stats
from api.schemas import AssetStatsResponse, DailyStatsResponse, GroupStatsResponse, SummaryStatsResponse

router = APIRouter(prefix="/api/stats", tags=["stats"])


@router.get("/summary", response_model=SummaryStatsResponse)
async def summary(
    request: Request,
    date_from: str | None = None,
    date_to: str | None = None,
    asset: str | None = None,
):
    db = request.app.state.db
    data = await get_summary_stats(db, date_from=date_from, date_to=date_to, asset=asset)
    return SummaryStatsResponse(**data)


@router.get("/daily", response_model=list[DailyStatsResponse])
async def daily(
    request: Request,
    date_from: str | None = None,
    date_to: str | None = None,
):
    db = request.app.state.db
    rows = await get_daily_stats(db, date_from=date_from, date_to=date_to)
    return [DailyStatsResponse(**r) for r in rows]


@router.get("/assets", response_model=list[AssetStatsResponse])
async def assets(
    request: Request,
    date_from: str | None = None,
    date_to: str | None = None,
):
    db = request.app.state.db
    rows = await get_asset_stats(db, date_from=date_from, date_to=date_to)
    return [AssetStatsResponse(**r) for r in rows]


@router.get("/groups", response_model=list[GroupStatsResponse])
async def groups(
    request: Request,
    date_from: str | None = None,
    date_to: str | None = None,
):
    db = request.app.state.db
    rows = await get_group_stats(db, date_from=date_from, date_to=date_to)
    return [GroupStatsResponse(**r) for r in rows]
