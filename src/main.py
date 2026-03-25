"""Punto de entrada del bot: config → broker → listener → shutdown/resumen."""
import asyncio
import logging
import signal
import sys

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))

from config import load_config
from broker.sim_adapter import SimAdapter
from broker.quotex_impl import QuotexAdapter, QuotexLoginError
from persistence import SignalStore
from visibility.metrics import Metrics
from visibility.logger import log_telegram_connected
from orchestrator import Orchestrator
from telegram.listener import create_client, start_listener, stop_listener

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(name)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger(__name__)

SHUTDOWN_STEP_TIMEOUT = 15


async def _safe_cleanup(coro, label: str) -> None:
    """Ejecuta un paso de cleanup con timeout y captura de errores."""
    try:
        await asyncio.wait_for(coro, timeout=SHUTDOWN_STEP_TIMEOUT)
    except asyncio.TimeoutError:
        logger.error("Timeout de %ds en shutdown: %s", SHUTDOWN_STEP_TIMEOUT, label)
    except Exception as exc:
        logger.error("Error en shutdown (%s): %s", label, exc)


async def async_main() -> None:
    try:
        cfg = load_config()
    except SystemExit as e:
        logger.error(str(e))
        sys.exit(1)

    metrics = Metrics()

    if not cfg.execution_enabled:
        broker = SimAdapter(initial_balance=cfg.trade_amount * 100, metrics=metrics)
    else:
        broker = QuotexAdapter(
            email=cfg.quotex_email,
            password=cfg.quotex_password,
            headless=cfg.quotex_headless,
            otc_fallback=cfg.quotex_otc_fallback,
        )

    try:
        await broker.connect()
    except QuotexLoginError as exc:
        logger.error("Login Quotex fallido: %s", exc)
        print(f"\n[ERROR] {exc}\n", file=sys.stderr, flush=True)
        sys.exit(1)
    except Exception as exc:
        logger.error("No se pudo conectar al broker: %s", exc)
        sys.exit(1)

    store: SignalStore | None = None
    session_id: int | None = None
    tg_client = None
    worker_task: asyncio.Task | None = None

    try:
        store = SignalStore(db_path=cfg.db_path)
        await store.init_db()
        orphaned = await store.cleanup_orphaned_ops()
        if orphaned:
            logger.warning("Limpiadas %d operaciones huérfanas de sesión anterior", orphaned)
        initial_balance = await broker.get_balance()
        session_id = await store.start_session(initial_balance=initial_balance)
        await store.save_balance_snapshot(initial_balance, demo=cfg.demo_only)
        logger.info("Sesión de persistencia iniciada (id=%s, balance=%.2f)", session_id, initial_balance)

        orchestrator = Orchestrator(
            config=cfg, broker=broker, metrics=metrics,
            store=store, session_id=session_id,
        )

        tg_client = create_client(cfg.telegram_api_id, cfg.telegram_api_hash, cfg.session_path)

        worker_task = await start_listener(
            client=tg_client,
            phone=cfg.telegram_phone,
            allowed_chat_ids=cfg.allowed_chat_ids,
            on_message=orchestrator.handle_message,
        )

        log_telegram_connected()
        status = (
            f"Bot activo. EXECUTION_ENABLED={cfg.execution_enabled} "
            f"DEMO_ONLY={cfg.demo_only} threshold={cfg.confidence_threshold:.2f} "
            f"amount={cfg.trade_amount:.2f}"
        )
        logger.info(status)
        print(f"\n{'='*60}")
        print(f"  {status}")
        print(f"  Escuchando {len(cfg.telegram_source_ids)} chat(s)...")
        print(f"  Clasificador: {cfg.ia_api_url}")
        print(f"{'='*60}\n", flush=True)

        stop_event = asyncio.Event()

        def handle_signal(sig: int, frame) -> None:
            stop_event.set()

        signal.signal(signal.SIGINT, handle_signal)
        signal.signal(signal.SIGTERM, handle_signal)

        heartbeat_interval = cfg.broker_heartbeat_interval_seconds or 0
        if cfg.execution_enabled and heartbeat_interval > 0:
            async def broker_heartbeat() -> None:
                while not stop_event.is_set():
                    try:
                        await asyncio.wait_for(stop_event.wait(), timeout=float(heartbeat_interval))
                    except asyncio.TimeoutError:
                        pass
                    if stop_event.is_set():
                        break
                    try:
                        await broker.get_balance()
                    except Exception as exc:
                        logger.warning("Heartbeat broker falló (se reconectará en próxima operación): %s", exc)
            asyncio.create_task(broker_heartbeat(), name="broker_heartbeat")
            logger.info("Heartbeat broker activo cada %ds", heartbeat_interval)

        await stop_event.wait()

    finally:
        logger.info("Cerrando bot...")

        if tg_client:
            await _safe_cleanup(
                stop_listener(tg_client, worker_task),
                "Telegram listener",
            )

        await _safe_cleanup(broker.disconnect(), "broker disconnect")

        if store and session_id is not None:
            await _safe_cleanup(
                store.end_session(session_id),
                "store end_session",
            )

        if store:
            await _safe_cleanup(store.close(), "store close")

        summary = metrics.get_summary()
        print("\n" + summary)
        logger.info(summary)


def main() -> None:
    try:
        asyncio.run(async_main())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
