"""Tipos para mensajes entrantes de Telegram."""
from dataclasses import dataclass
from typing import Optional, Union
from datetime import datetime


@dataclass
class IncomingMessage:
    """Mensaje de texto recibido de una fuente Telegram configurada."""

    origin_chat_id: int
    text: str
    timestamp: Union[datetime, float]
    chat_name: Optional[str] = None
