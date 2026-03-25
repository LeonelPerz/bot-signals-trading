"""Adaptador real de Quotex usando PyQuotex (WebSocket, sin Chrome)."""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta, timezone
from typing import TYPE_CHECKING

from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    before_sleep_log,
    retry_if_exception_type,
)
from pyquotex.stable_api import Quotex
from pyquotex.config import load_session as _load_pyquotex_session

from .adapter import IBrokerAdapter, PlaceOrderResult
from .pin_manager import PinManager
import broker.pin_bridge as pin_bridge

if TYPE_CHECKING:
    from ia_signals.types import SignalPayload

logger = logging.getLogger(__name__)


class QuotexLoginError(Exception):
    """Error de autenticación (credenciales o PIN). No se debe reintentar connect()."""


CONNECT_MAX_RETRIES = 5
CONNECT_BACKOFF_BASE = 2
CONNECT_BACKOFF_MAX = 60
BUY_TIMEOUT = 15
PENDING_TIMEOUT = 15
CHECK_WIN_TIMEOUT = 30
DEAL_DETECT_POLL_INTERVAL = 1.0
DEAL_DETECT_MAX_ATTEMPTS = 30


class QuotexAdapter(IBrokerAdapter):
    """Adaptador real que ejecuta operaciones en Quotex vía pyquotex (WebSocket)."""

    def __init__(
        self,
        email: str,
        password: str,
        headless: bool = True,
        otc_fallback: bool = True,
    ) -> None:
        self._email = email
        self._password = password
        self._otc_fallback = otc_fallback
        self._client: Quotex | None = None
        self._connected = False
        self._pin_manager = PinManager()
        self._profile_offset: int | None = None

    @retry(
        stop=stop_after_attempt(CONNECT_MAX_RETRIES),
        wait=wait_exponential(multiplier=CONNECT_BACKOFF_BASE, max=CONNECT_BACKOFF_MAX),
        retry=retry_if_exception_type(ConnectionError),
        before_sleep=before_sleep_log(logger, logging.WARNING),
        reraise=True,
    )
    async def connect(self) -> None:
        self._client = Quotex(
            email=self._email,
            password=self._password,
            lang="es",
        )
        # Fix: cargar sesión por email (workaround bug pyquotex load_session)
        self._client.session_data = _load_pyquotex_session(self._email)
        pin_bridge.install(self._pin_manager)

        check, reason = await self._client.connect()
        if not check:
            msg = f"No se pudo conectar a Quotex: {reason}"
            if reason and "Login failed" in reason:
                raise QuotexLoginError(
                    msg + " Revise: 1) PIN correcto y copiado sin espacios, "
                    "2) PIN introducido antes de expirar (~5 min), "
                    "3) Si sigue fallando, reinicie el bot y use el nuevo PIN que Quotex envía por email."
                )
            raise ConnectionError(msg)
        self._connected = True
        self._profile_offset = await self._fetch_profile_offset()
        logger.info("Conexión Quotex establecida (WebSocket, offset=%s)", self._profile_offset)

    async def _fetch_profile_offset(self) -> int:
        """Get profile timezone offset in seconds, with retries."""
        for attempt in range(5):
            try:
                profile = await self._client.get_profile()
                if profile and hasattr(profile, "offset"):
                    return profile.offset
            except Exception:
                pass
            await asyncio.sleep(1 + attempt)
        logger.warning("No se pudo obtener profile offset, usando -10800 (UTC-3)")
        return -10800

    async def _verify_session(self) -> bool:
        """Comprueba que la sesión siga viva (get_balance). No usa _ensure_connected."""
        if not self._client:
            return False
        try:
            balance = await self._client.get_balance()
            if balance is None or (isinstance(balance, (int, float)) and balance < 0):
                return False
            return True
        except Exception as e:
            logger.debug("Verificación de sesión fallida: %s", e)
            return False

    async def _ensure_connected(self) -> None:
        """Reconecta si la conexión se perdió o la sesión ya no es válida."""
        if self._connected and self._client:
            if await self._verify_session():
                return
            logger.warning("Sesión inválida o caída, reconectando...")
            try:
                await self._client.close()
            except Exception:
                pass
            self._client = None
            self._connected = False
        if not self._connected or not self._client:
            logger.warning("Conexión perdida, intentando reconectar...")
            await self.connect()

    async def disconnect(self) -> None:
        if self._connected and self._client:
            await self._client.close()
            self._connected = False
            logger.info("Conexión Quotex cerrada")

    async def get_balance(self) -> float:
        await self._ensure_connected()
        return await self._client.get_balance()

    async def _resolve_asset(self, asset: str) -> str | None:
        """Usa get_available_asset de PyQuotex con fallback OTC automático."""
        resolved, info = await self._client.get_available_asset(
            asset, force_open=self._otc_fallback
        )
        if not info or not info[2]:
            logger.warning("Asset %s no disponible (cerrado, OTC también)", asset)
            return None

        if resolved != asset:
            logger.info("Asset %s cerrado, usando: %s", asset, resolved)
        return resolved

    async def place_order(
        self,
        signal: "SignalPayload",
        amount: float,
        demo: bool,
    ) -> PlaceOrderResult:
        await self._ensure_connected()

        mode = "PRACTICE" if demo else "REAL"
        await self._client.change_account(mode)

        resolved_asset = await self._resolve_asset(signal.asset)
        if resolved_asset is None:
            return PlaceOrderResult(success=False, error=f"Asset {signal.asset} cerrado")

        logger.info(
            "Ejecutando: %s %s $%.2f expiry=%ds mode=%s",
            resolved_asset, signal.direction, amount, signal.expiry_seconds, mode,
        )

        try:
            status, buy_info = await asyncio.wait_for(
                self._client.buy(
                    amount, resolved_asset, signal.direction, signal.expiry_seconds
                ),
                timeout=BUY_TIMEOUT,
            )
        except asyncio.TimeoutError:
            logger.error("Timeout de %ds ejecutando trade en Quotex", BUY_TIMEOUT)
            self._connected = False
            return PlaceOrderResult(success=False, error=f"Timeout ({BUY_TIMEOUT}s) ejecutando trade")
        except Exception as exc:
            logger.exception("Error ejecutando trade en Quotex")
            err_msg = str(exc)
            if isinstance(exc, TypeError) and "NoneType" in err_msg and "subscriptable" in err_msg:
                self._connected = False
                err_msg = (
                    "Perfil/sesión inválida: Quotex no devolvió datos de perfil "
                    "(sesión expirada o API sin 'data'). Reconectar o revisar credenciales."
                )
            return PlaceOrderResult(success=False, error=err_msg)

        if not status:
            reason = str(buy_info) if buy_info else "sin detalle"
            logger.warning("Trade rechazado: %s", reason)
            return PlaceOrderResult(success=False, error=f"Trade rechazado: {reason}")

        buy_id = buy_info.get("id") if isinstance(buy_info, dict) else getattr(buy_info, "id", buy_info)
        order_id = str(buy_id)
        logger.info("Trade aceptado, order_id=%s. Esperando resultado...", order_id)

        try:
            win_raw = await asyncio.wait_for(
                self._client.check_win(buy_id),
                timeout=CHECK_WIN_TIMEOUT,
            )
            profit = self._client.get_profit()
            win = win_raw == "win" if isinstance(win_raw, str) else bool(win_raw)
        except asyncio.TimeoutError:
            logger.error("Timeout de %ds esperando resultado de operación", CHECK_WIN_TIMEOUT)
            return PlaceOrderResult(
                success=True,
                order_id=order_id,
                win=None,
                profit=None,
            )
        except Exception as exc:
            logger.warning("No se pudo obtener resultado de operación: %s", exc)
            return PlaceOrderResult(
                success=True,
                order_id=order_id,
                win=None,
                profit=None,
            )

        return PlaceOrderResult(
            success=True,
            order_id=order_id,
            win=win,
            profit=profit,
        )

    @staticmethod
    def _utc_to_quotex_local(iso_utc: str, offset_seconds: int) -> str:
        """Convert ISO UTC string to PyQuotex local time format 'dd/mm HH:MM:SS'.

        PyQuotex's ``open_pending`` internally calls ``get_next_timeframe`` which
        expects the opening time expressed in the user's local timezone using the
        format ``dd/mm HH:MM:SS``.  It then subtracts the profile *offset* to
        obtain UTC.  We therefore need to convert from UTC → user-local before
        handing the value over.
        """
        utc_dt = datetime.fromisoformat(iso_utc.replace("Z", "+00:00"))
        local_dt = utc_dt + timedelta(seconds=offset_seconds)
        return local_dt.strftime("%d/%m %H:%M:%S")

    async def _wait_for_deal_id(self, open_time_utc: str) -> int | None:
        """Wait until the pending order becomes a live deal and return its buy_id.

        PyQuotex sets ``api.buy_id`` when the WebSocket ``newDeal`` message arrives.
        We snapshot the current ``buy_id`` *before* entry time, then poll until it
        changes — that new value is the real deal ID usable with ``check_win``.
        """
        entry_dt = datetime.fromisoformat(open_time_utc.replace("Z", "+00:00"))
        now = datetime.now(timezone.utc)
        wait_secs = (entry_dt - now).total_seconds()

        old_buy_id = getattr(self._client.api, "buy_id", None)
        logger.info(
            "Esperando deal_id — entry en %.1fs, buy_id previo=%s",
            max(wait_secs, 0), old_buy_id,
        )

        if wait_secs > 0:
            await asyncio.sleep(wait_secs)

        for attempt in range(DEAL_DETECT_MAX_ATTEMPTS):
            current_buy_id = getattr(self._client.api, "buy_id", None)
            if current_buy_id is not None and current_buy_id != old_buy_id:
                logger.info(
                    "deal_id detectado: %s (intento %d)", current_buy_id, attempt + 1,
                )
                return current_buy_id
            await asyncio.sleep(DEAL_DETECT_POLL_INTERVAL)

        logger.warning(
            "No se detectó cambio de buy_id tras %d intentos (old=%s, current=%s)",
            DEAL_DETECT_MAX_ATTEMPTS, old_buy_id,
            getattr(self._client.api, "buy_id", None),
        )
        return None

    async def place_pending_order(
        self,
        signal: "SignalPayload",
        amount: float,
        demo: bool,
        open_time_utc: str,
    ) -> PlaceOrderResult:
        await self._ensure_connected()

        mode = "PRACTICE" if demo else "REAL"
        await self._client.change_account(mode)

        resolved_asset = await self._resolve_asset(signal.asset)
        if resolved_asset is None:
            return PlaceOrderResult(success=False, error=f"Asset {signal.asset} cerrado")

        if self._profile_offset is None:
            self._profile_offset = await self._fetch_profile_offset()
        pq_open_time = self._utc_to_quotex_local(open_time_utc, self._profile_offset)

        logger.info(
            "Programando pending: %s %s $%.2f expiry=%ds open_time=%s (local=%s) mode=%s",
            resolved_asset, signal.direction, amount, signal.expiry_seconds,
            open_time_utc, pq_open_time, mode,
        )

        try:
            status, pending_info = await asyncio.wait_for(
                self._client.open_pending(
                    amount, resolved_asset, signal.direction,
                    signal.expiry_seconds, pq_open_time,
                ),
                timeout=PENDING_TIMEOUT,
            )
        except asyncio.TimeoutError:
            logger.error("Timeout de %ds programando pending en Quotex", PENDING_TIMEOUT)
            self._connected = False
            return PlaceOrderResult(success=False, error=f"Timeout ({PENDING_TIMEOUT}s) programando pending")
        except Exception as exc:
            logger.exception("Error programando pending en Quotex")
            err_msg = str(exc)
            if isinstance(exc, TypeError) and "NoneType" in err_msg and "subscriptable" in err_msg:
                self._connected = False
                err_msg = (
                    "Perfil/sesión inválida: Quotex no devolvió datos de perfil "
                    "(sesión expirada o API sin 'data'). Reconectar o revisar credenciales."
                )
            return PlaceOrderResult(success=False, error=err_msg)

        if not status:
            reason = str(pending_info) if pending_info else "sin detalle"
            logger.warning("Pending rechazado: %s", reason)
            return PlaceOrderResult(success=False, error=f"Pending rechazado: {reason}")

        pending_ticket = (
            pending_info.get("pending", {}).get("ticket")
            if isinstance(pending_info, dict)
            else getattr(pending_info, "ticket", pending_info)
        )
        logger.info("Pending aceptado, ticket=%s. Esperando ejecución...", pending_ticket)

        deal_id = await self._wait_for_deal_id(open_time_utc)
        if deal_id is None:
            logger.error("No se pudo obtener deal_id para pending ticket=%s", pending_ticket)
            return PlaceOrderResult(
                success=True, order_id=str(pending_ticket), win=None, profit=None,
            )

        order_id = str(deal_id)
        logger.info("Pending ejecutado, deal_id=%s. Esperando resultado...", order_id)

        try:
            win_raw = await asyncio.wait_for(
                self._client.check_win(deal_id),
                timeout=signal.expiry_seconds + 30,
            )
            profit = self._client.get_profit()
            win = win_raw == "win" if isinstance(win_raw, str) else bool(win_raw)
        except asyncio.TimeoutError:
            logger.error(
                "Timeout de %ds esperando resultado (deal_id=%s)",
                signal.expiry_seconds + 30, deal_id,
            )
            return PlaceOrderResult(success=True, order_id=order_id, win=None, profit=None)
        except Exception as exc:
            logger.warning("No se pudo obtener resultado de pending: %s", exc)
            return PlaceOrderResult(success=True, order_id=order_id, win=None, profit=None)

        return PlaceOrderResult(
            success=True,
            order_id=order_id,
            win=win,
            profit=profit,
        )
