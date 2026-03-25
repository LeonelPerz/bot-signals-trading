"""Esquema y tipos de configuración (env)."""
from dataclasses import dataclass
from typing import List


@dataclass(frozen=True)
class Config:
    """Configuración cargada desde variables de entorno."""

    telegram_api_id: int
    telegram_api_hash: str
    telegram_phone: str
    telegram_source_ids: List[int]  # chat_id numéricos
    ia_api_url: str
    ia_api_key: str
    confidence_threshold: float  # 0..1
    trade_amount: float
    demo_only: bool
    execution_enabled: bool
    quotex_email: str
    quotex_password: str
    quotex_headless: bool
    quotex_otc_fallback: bool
    db_path: str = "signals.db"
    session_path: str = "bot_signals_session"
    broker_heartbeat_interval_seconds: int = 120  # 0 = desactivado

    @property
    def allowed_chat_ids(self) -> set[int]:
        return set(self.telegram_source_ids)


REQUIRED_VARS = [
    "TELEGRAM_API_ID",
    "TELEGRAM_API_HASH",
    "TELEGRAM_PHONE",
    "TELEGRAM_SOURCE_IDS",
    "IA_API_URL",
    "CONFIDENCE_THRESHOLD",
    "TRADE_AMOUNT",
    "DEMO_ONLY",
    "EXECUTION_ENABLED",
]

QUOTEX_VARS = ["QUOTEX_EMAIL", "QUOTEX_PASSWORD"]
