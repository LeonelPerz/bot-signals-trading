"""Listener de Telegram via Telethon (client API / userbot).

Escucha mensajes en grupos/canales donde el usuario está,
sin necesidad de agregar un bot.
"""
import asyncio
import logging
import os
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Awaitable, Callable

from telethon import TelegramClient, events

from .types import IncomingMessage

logger = logging.getLogger(__name__)

DEFAULT_SESSION_NAME = "bot_signals_session"
_CODE_FILE = "/data/telegram_code.txt"
_CODE_TIMEOUT_SECS = 300
_QUEUE_MAX_SIZE = 100


def _code_callback() -> str:
    """Lee el código de verificación de Telegram desde env var o archivo.

    Usa threading.Event para no bloquear el event loop de asyncio,
    dado que Telethon invoca este callback sincrónicamente.
    """
    env_code = os.environ.get("TELEGRAM_CODE", "").strip()
    if env_code:
        logger.info("Código Telegram leído desde TELEGRAM_CODE env var")
        return env_code

    code_path = Path(os.environ.get("TELEGRAM_CODE_FILE", _CODE_FILE))

    if code_path.exists():
        code = code_path.read_text().strip()
        if code:
            logger.info("Código Telegram leído desde %s", code_path)
            code_path.unlink(missing_ok=True)
            return code

    logger.warning(
        "⏳ Telegram requiere código de verificación. "
        "Opciones para proporcionarlo:\n"
        "  1. docker compose exec bot sh -c 'echo TU_CODIGO > %s'\n"
        "  2. Reiniciar con: TELEGRAM_CODE=12345 docker compose up bot\n"
        "Esperando hasta %d segundos...",
        code_path,
        _CODE_TIMEOUT_SECS,
    )

    found = threading.Event()
    result: list[str] = []

    def _poll() -> None:
        for _ in range(_CODE_TIMEOUT_SECS):
            ec = os.environ.get("TELEGRAM_CODE", "").strip()
            if ec:
                result.append(ec)
                found.set()
                return

            if code_path.exists():
                c = code_path.read_text().strip()
                if c:
                    result.append(c)
                    code_path.unlink(missing_ok=True)
                    found.set()
                    return

            found.wait(timeout=1)
            if found.is_set():
                return

    poll_thread = threading.Thread(target=_poll, daemon=True)
    poll_thread.start()
    poll_thread.join(timeout=_CODE_TIMEOUT_SECS + 5)

    if result:
        logger.info("Código Telegram recibido")
        return result[0]

    raise TimeoutError(
        f"No se recibió código de verificación de Telegram en {_CODE_TIMEOUT_SECS // 60} minutos. "
        "Reinicia el bot proporcionando el código."
    )


def create_client(api_id: int, api_hash: str, session_path: str = "") -> TelegramClient:
    """Crea el cliente Telethon (no conecta aún)."""
    session = session_path or DEFAULT_SESSION_NAME
    return TelegramClient(session, api_id, api_hash)


async def start_listener(
    client: TelegramClient,
    phone: str,
    allowed_chat_ids: set[int],
    on_message: Callable[[IncomingMessage], Awaitable[None]],
    queue_size: int = _QUEUE_MAX_SIZE,
) -> asyncio.Task:
    """Conecta el cliente, crea una cola de mensajes y lanza el worker.

    Retorna la Task del worker para que main.py pueda cancelarla en shutdown.
    """
    await client.start(phone=phone, code_callback=_code_callback)
    logger.info("Conexión Telegram activa (cuenta: %s)", phone)

    queue: asyncio.Queue[IncomingMessage] = asyncio.Queue(maxsize=queue_size)

    async def _worker() -> None:
        while True:
            msg = await queue.get()
            try:
                await on_message(msg)
            except Exception as e:
                logger.exception("Error en callback de mensaje: %s", e)
            finally:
                queue.task_done()

    worker_task = asyncio.create_task(_worker(), name="telegram-msg-worker")

    chat_name_cache: dict[int, str | None] = {}

    async def _resolve_chat_name(chat_id: int) -> str | None:
        if chat_id in chat_name_cache:
            return chat_name_cache[chat_id]
        try:
            entity = await client.get_entity(chat_id)
            name = getattr(entity, "title", None) or getattr(entity, "first_name", None)
            chat_name_cache[chat_id] = name
            return name
        except Exception as exc:
            logger.debug("No se pudo resolver nombre para chat %d: %s", chat_id, exc)
            chat_name_cache[chat_id] = None
            return None

    @client.on(events.NewMessage(chats=list(allowed_chat_ids) if allowed_chat_ids else None))
    async def handle_new_message(event: events.NewMessage.Event) -> None:
        if not event.message or not event.message.text:
            return

        chat_id = event.chat_id or 0
        if allowed_chat_ids and chat_id not in allowed_chat_ids:
            return

        chat_name = await _resolve_chat_name(chat_id)

        msg = IncomingMessage(
            origin_chat_id=chat_id,
            text=event.message.text,
            timestamp=event.message.date or datetime.now(timezone.utc),
            chat_name=chat_name,
        )

        try:
            queue.put_nowait(msg)
        except asyncio.QueueFull:
            logger.warning("Cola de mensajes llena (%d), descartando mensaje", queue_size)

    return worker_task


async def stop_listener(client: TelegramClient, worker_task: asyncio.Task | None = None) -> None:
    """Desconecta el cliente Telethon y cancela el worker."""
    if worker_task and not worker_task.done():
        worker_task.cancel()
        try:
            await worker_task
        except asyncio.CancelledError:
            pass

    if client.is_connected():
        await client.disconnect()
        logger.info("Conexión Telegram cerrada")
