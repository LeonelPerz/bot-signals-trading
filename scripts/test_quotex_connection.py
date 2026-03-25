"""Script para probar la conexión a Quotex y guardar la sesión."""
import asyncio
import sys
import logging
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(message)s", stream=sys.stdout)

from config import load_config


async def main():
    cfg = load_config()
    print(f"\n{'='*50}")
    print(f"  Email: {cfg.quotex_email}")
    print(f"  Modo: {'DEMO' if cfg.demo_only else 'REAL'}")
    print(f"{'='*50}\n")

    from pyquotex.stable_api import Quotex

    client = Quotex(
        email=cfg.quotex_email,
        password=cfg.quotex_password,
        lang="es",
    )

    print("Conectando a Quotex por WebSocket...")
    print("(Si te pide un PIN, revisá tu email)\n")

    check, reason = await client.connect()
    if not check:
        print(f"\nERROR: {reason}")
        return

    print("\nConectado!")
    balance = await client.get_balance()
    print(f"Balance: ${balance:.2f}")

    client.set_account_mode("PRACTICE")
    demo_balance = await client.get_balance()
    print(f"Balance demo: ${demo_balance:.2f}")

    await client.close()
    print("\nDesconectado. Sesión guardada para futuras ejecuciones.")


if __name__ == "__main__":
    asyncio.run(main())
