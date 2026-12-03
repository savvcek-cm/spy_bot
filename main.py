import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from config import BOT_TOKEN, validate_config
from database.connection import init_db, close_db
from database.permissions import initialize_permissions
from database.achievements import initialize_achievements
from handlers import get_routers
from services.data_loader import load_all_game_data
from services.logging_service import setup_logging
from services.cards import initialize_cards


async def main():
    setup_logging()
    logger = logging.getLogger("spy_bot")

    validate_config()

    bot = Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(
            parse_mode=ParseMode.HTML
        ),
    )

    dispatcher = Dispatcher()

    for router in get_routers():
        dispatcher.include_router(router)

    database_initialized = False

    try:
        logger.info("Инициализация базы данных...")

        await init_db()
        database_initialized = True

        await initialize_permissions()

        game_data = load_all_game_data()
        await initialize_achievements(
            game_data["achievements"]
        )

        inserted_cards = await initialize_cards()
        logger.info(
            "Карточки магазина добавлены: %s",
            inserted_cards,
        )

        logger.info("Игровые данные загружены.")
        logger.info("Spy Bot запускается...")

        await dispatcher.start_polling(
            bot,
            allowed_updates=dispatcher.resolve_used_update_types(),
        )

    except Exception:
        logger.exception("Ошибка во время работы бота.")
        raise

    finally:
        await bot.session.close()

        if database_initialized:
            await close_db()

        logger.info("Spy Bot остановлен.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logging.info("Работа бота остановлена.")
