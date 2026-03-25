"""Pydantic response models for the Signals Dashboard API."""
from __future__ import annotations

import re
from typing import Generic, TypeVar

from pydantic import BaseModel, field_validator

T = TypeVar("T")

_NAIVE_DT_RE = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")


def _ensure_utc_iso(v: str | None) -> str | None:
    """Convert SQLite naive datetime ('YYYY-MM-DD HH:MM:SS') to ISO UTC ('...T...Z')."""
    if v is None:
        return v
    if _NAIVE_DT_RE.match(v):
        return v.replace(" ", "T") + "Z"
    return v


class SignalResponse(BaseModel):
    id: int
    session_id: int | None
    source_chat_id: int
    asset: str
    direction: str
    expiry_seconds: int
    confidence: float
    comment: str | None
    entry_time: str | None
    utc_offset: int | None
    max_martingale: int
    status: str
    created_at: str
    chat_name: str | None = None
    result: str | None = None
    total_profit: float | None = None
    trades_count: int = 0
    balance_after: float | None = None

    _fix_created_at = field_validator("created_at", mode="before")(_ensure_utc_iso)


class TradeResponse(BaseModel):
    id: int
    signal_id: int
    amount: float
    demo: bool
    simulated: bool
    level: int
    success: bool
    win: bool | None
    profit: float | None
    order_id: str | None
    error: str | None
    executed_at: str

    _fix_executed_at = field_validator("executed_at", mode="before")(_ensure_utc_iso)


class SignalDetailResponse(SignalResponse):
    raw_text: str
    trades: list[TradeResponse]


class PaginatedResponse(BaseModel, Generic[T]):
    data: list[T]
    total: int
    page: int
    per_page: int
    total_pages: int


class SummaryStatsResponse(BaseModel):
    total_signals: int
    total_executed: int
    total_trades: int
    wins: int
    losses: int
    win_rate: float
    total_invested: float
    total_profit: float
    roi: float
    avg_profit_per_trade: float
    best_streak: int
    worst_streak: int
    signals_by_status: dict[str, int]


class DailyStatsResponse(BaseModel):
    date: str
    signals: int
    trades: int
    wins: int
    losses: int
    win_rate: float
    profit: float
    invested: float
    roi: float


class AssetStatsResponse(BaseModel):
    asset: str
    total_trades: int
    wins: int
    losses: int
    win_rate: float
    total_profit: float
    total_invested: float
    roi: float


class PendingOpResponse(BaseModel):
    id: int
    signal_id: int | None
    asset: str
    direction: str
    expiry_seconds: int
    amount: float
    demo: bool
    chat_name: str | None
    status: str
    current_level: int
    max_level: int
    open_time_utc: str | None
    started_at: str
    updated_at: str

    _fix_ts = field_validator("started_at", "updated_at", mode="before")(_ensure_utc_iso)


class BalanceResponse(BaseModel):
    balance: float
    demo: bool
    captured_at: str

    _fix_captured_at = field_validator("captured_at", mode="before")(_ensure_utc_iso)


class GroupStatsResponse(BaseModel):
    group_name: str
    source_chat_id: int
    total_trades: int
    wins: int
    losses: int
    win_rate: float
    total_profit: float
    total_invested: float
    roi: float


class AuthStatusResponse(BaseModel):
    status: str
    message: str | None = None
    requested_at: str | None = None


class PinSubmitRequest(BaseModel):
    code: str


class PinSubmitResponse(BaseModel):
    success: bool
    error: str | None = None
