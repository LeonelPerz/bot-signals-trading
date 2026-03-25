"""Utilitario: lista todos los grupos y canales de tu cuenta Telegram con sus IDs."""
import asyncio
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from dotenv import load_dotenv
from telethon import TelegramClient
from telethon.tl.types import Channel, Chat, User

load_dotenv(Path(__file__).resolve().parent.parent / ".env", override=True)

API_ID = int(os.environ.get("TELEGRAM_API_ID", "0") or "0")
API_HASH = os.environ.get("TELEGRAM_API_HASH", "")
PHONE = os.environ.get("TELEGRAM_PHONE", "")


async def main():
    client = TelegramClient("bot_signals_session", API_ID, API_HASH)
    await client.start(phone=PHONE)

    print("\n" + "=" * 70)
    print("  TUS GRUPOS Y CANALES DE TELEGRAM")
    print("=" * 70)

    groups = []
    channels = []
    async for dialog in client.iter_dialogs():
        entity = dialog.entity
        if isinstance(entity, Channel):
            chat_id = -100 * 10 ** (len(str(entity.id))) + entity.id
            real_id = int(f"-100{entity.id}")
            if entity.megagroup or entity.gigagroup:
                groups.append((dialog.name, real_id))
            else:
                channels.append((dialog.name, real_id))
        elif isinstance(entity, Chat):
            groups.append((dialog.name, -entity.id))

    if channels:
        print(f"\n📢 CANALES ({len(channels)}):")
        print("-" * 70)
        for name, cid in sorted(channels, key=lambda x: x[0].lower()):
            print(f"  {cid:<20} {name}")

    if groups:
        print(f"\n👥 GRUPOS ({len(groups)}):")
        print("-" * 70)
        for name, cid in sorted(groups, key=lambda x: x[0].lower()):
            print(f"  {cid:<20} {name}")

    print("\n" + "=" * 70)
    print("  Copia los IDs que necesites a TELEGRAM_SOURCE_IDS en .env")
    print("  Ejemplo: TELEGRAM_SOURCE_IDS=-1001234567890,-1009876543210")
    print("=" * 70 + "\n")

    await client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
