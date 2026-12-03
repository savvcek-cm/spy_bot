import asyncio
import logging
import sys

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramAPIError

from config import BOT_TOKEN, BOT_USERNAME, OWNER_ID, validate_config
from database.connection import init_db, close_db
from database.permissions import initialize_permissions
from database.achievements import initialize_achievements
from handlers import get_routers
from services.data_loader import load_all_game_data
from services.logging_service import setup_logging
from services.cards import initialize_cards
from services.game_timers import restore_game_timers, cancel_all_game_timers
from services.room_cleanup import run_room_cleanup


def configure_runtime_logging() -> None:
    """Ensure startup and aiogram errors are visible in Railway runtime logs."""
    root = logging.getLogger()
    root.setLevel(logging.INFO)

    if not any(
        isinstance(handler, logging.StreamHandler)
        and getattr(handler, "stream", None) is sys.stderr
        for handler in root.handlers
    ):
        handler = logging.StreamHandler(sys.stderr)
        handler.setFormatter(
            logging.Formatter(
                "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
            )
        )
        root.addHandler(handler)

    logging.getLogger("aiogram").setLevel(logging.INFO)


async def notify_owner_startup(bot: Bot, logger: logging.Logger) -> None:
    """Send the owner a concise confirmation after successful initialization."""
    if OWNER_ID <= 0:
        logger.warning("Owner startup notification skipped: OWNER_ID is not configured")
        return

    try:
        await bot.send_message(OWNER_ID, "✅ Spy Bot запущен. Обновление завершено.")
        logger.info("Owner startup notification sent")
    except TelegramAPIError:
        logger.exception("Could not send startup notification to OWNER_ID=%s", OWNER_ID)


async def main() -> None:
    setup_logging()
    configure_runtime_logging()
    logger = logging.getLogger("spy_bot")

    logger.info("Starting Spy Bot runtime diagnostics")
    validate_config()

    bot = Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )

    database_initialized = False
    room_cleanup_task: asyncio.Task | None = None

    try:
        # Validate the actual Telegram credential before initializing the app.
        # The token itself is never logged.
        try:
            me = await bot.get_me()
        except TelegramAPIError:
            logger.exception(
                "Telegram authentication/API check failed. "
                "Check BOT_TOKEN in Railway Variables."
            )
            raise

        actual_username = (me.username or "").lstrip("@")
        configured_username = BOT_USERNAME.lstrip("@")

        logger.info(
            "Telegram authentication successful: bot_id=%s username=@%s",
            me.id,
            actual_username or "not-set",
        )

        if configured_username and actual_username.lower() != configured_username.lower():
            logger.warning(
                "BOT_USERNAME mismatch: configured=@%s, Telegram returned=@%s. "
                "Using the actual Telegram bot identity.",
                configured_username,
                actual_username or "not-set",
            )

        dispatcher = Dispatcher()

        routers = get_routers()
        if not routers:
            raise RuntimeError("No Telegram routers are registered")

        for router in routers:
            dispatcher.include_router(router)

        logger.info(
            "Registered %s routers; updates=%s",
            len(routers),
            dispatcher.resolve_used_update_types(),
        )

        logger.info("Initializing database...")
        await init_db()
        database_initialized = True

        await initialize_permissions()

        game_data = load_all_game_data()
        await initialize_achievements(game_data["achievements"])

        inserted_cards = await initialize_cards()
        logger.info("Shop cards initialized: %s", inserted_cards)
        restored_timers = await restore_game_timers(bot)
        logger.info("Restored game timers: %s", restored_timers)
        room_cleanup_task = asyncio.create_task(run_room_cleanup(bot), name="spy-room-idle-cleanup")
        logger.info("Started 15-minute idle room cleanup")
        logger.info("Database and game data initialized successfully")

        await notify_owner_startup(bot, logger)

        logger.info(
            "Starting Telegram polling for @%s (bot_id=%s)",
            actual_username or "unknown",
            me.id,
        )

        await dispatcher.start_polling(
            bot,
            allowed_updates=dispatcher.resolve_used_update_types(),
            drop_pending_updates=False,
        )

    except Exception:
        logger.exception("Fatal error in Spy Bot runtime")
        raise

    finally:
        if room_cleanup_task is not None:
            room_cleanup_task.cancel()
            try:
                await room_cleanup_task
            except asyncio.CancelledError:
                pass

        await cancel_all_game_timers()
        await bot.session.close()

        if database_initialized:
            await close_db()

        logger.info("Spy Bot runtime stopped")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logging.getLogger("spy_bot").info("Shutdown requested")
