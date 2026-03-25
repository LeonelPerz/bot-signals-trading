"""Carga y validación de configuración desde entorno."""
from pathlib import Path

from dotenv import load_dotenv
import os

from .schema import Config, REQUIRED_VARS, QUOTEX_VARS


def _get_env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def _parse_source_ids(value: str) -> list[int]:
    if not value:
        return []
    ids = []
    for part in value.split(","):
        part = part.strip()
        if part:
            try:
                ids.append(int(part))
            except ValueError:
                raise ValueError(
                    f"TELEGRAM_SOURCE_IDS debe contener enteros separados por coma; valor inválido: {part!r}"
                )
    return ids


def load_config() -> Config:
    """
    Carga configuración desde variables de entorno (.env si existe).
    Falla con mensaje claro si falta alguna variable crítica.
    """
    project_root = Path(__file__).resolve().parent.parent.parent
    env_file = project_root / ".env"
    if env_file.exists():
        load_dotenv(env_file, override=True)

    missing = []
    for var in REQUIRED_VARS:
        if not _get_env(var):
            missing.append(var)

    execution_enabled = _get_env("EXECUTION_ENABLED", "false").lower() in ("true", "1", "yes")
    if execution_enabled:
        for var in QUOTEX_VARS:
            if not _get_env(var):
                missing.append(var)

    if missing:
        raise SystemExit(
            f"Faltan variables de entorno requeridas: {', '.join(missing)}. "
            "Revisa .env.example y configura .env (no versionado)."
        )

    api_id_str = _get_env("TELEGRAM_API_ID")
    try:
        telegram_api_id = int(api_id_str)
    except ValueError:
        raise SystemExit(f"TELEGRAM_API_ID debe ser un entero; valor: {api_id_str!r}")

    try:
        source_ids = _parse_source_ids(_get_env("TELEGRAM_SOURCE_IDS"))
    except ValueError as e:
        raise SystemExit(str(e))

    threshold_str = _get_env("CONFIDENCE_THRESHOLD", "0.7")
    try:
        confidence_threshold = float(threshold_str)
    except ValueError:
        raise SystemExit(f"CONFIDENCE_THRESHOLD debe ser un número; valor: {threshold_str!r}")
    if not (0 <= confidence_threshold <= 1):
        raise SystemExit(f"CONFIDENCE_THRESHOLD debe estar entre 0 y 1; valor: {confidence_threshold}")

    amount_str = _get_env("TRADE_AMOUNT", "10")
    try:
        trade_amount = float(amount_str)
    except ValueError:
        raise SystemExit(f"TRADE_AMOUNT debe ser un número; valor: {amount_str!r}")

    demo_only = _get_env("DEMO_ONLY", "true").lower() in ("true", "1", "yes")

    quotex_headless = _get_env("QUOTEX_HEADLESS", "true").lower() in ("true", "1", "yes")
    quotex_otc_fallback = _get_env("QUOTEX_OTC_FALLBACK", "true").lower() in ("true", "1", "yes")

    db_path = _get_env("DB_PATH", "signals.db")
    session_path = _get_env("SESSION_PATH", "bot_signals_session")

    heartbeat_str = _get_env("BROKER_HEARTBEAT_INTERVAL_SECONDS", "120")
    try:
        broker_heartbeat_interval_seconds = max(0, int(heartbeat_str))
    except ValueError:
        broker_heartbeat_interval_seconds = 120

    return Config(
        telegram_api_id=telegram_api_id,
        telegram_api_hash=_get_env("TELEGRAM_API_HASH"),
        telegram_phone=_get_env("TELEGRAM_PHONE"),
        telegram_source_ids=source_ids,
        ia_api_url=_get_env("IA_API_URL"),
        ia_api_key=_get_env("IA_API_KEY"),
        confidence_threshold=confidence_threshold,
        trade_amount=trade_amount,
        demo_only=demo_only,
        execution_enabled=execution_enabled,
        quotex_email=_get_env("QUOTEX_EMAIL"),
        quotex_password=_get_env("QUOTEX_PASSWORD"),
        quotex_headless=quotex_headless,
        quotex_otc_fallback=quotex_otc_fallback,
        db_path=db_path,
        session_path=session_path,
        broker_heartbeat_interval_seconds=broker_heartbeat_interval_seconds,
    )
