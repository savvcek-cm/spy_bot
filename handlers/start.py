"""
Стартовые команды и приветствие Spy Bot.
Главное меню в личном чате отправляется фотокарточкой.
"""
import logging
from pathlib import Path

from aiogram import F, Router
from aiogram.enums import ChatType
from aiogram.filters import Command, CommandStart
from aiogram.types import CallbackQuery, FSInputFile, Message

from database.users import register_user
from keyboards.group_game import play_menu_keyboard
from keyboards.main_menu import main_menu_keyboard
from services.ui_theme import panel
from utils.texts import BOT_WELCOME

router = Router(name="start")
logger = logging.getLogger(__name__)
MAIN_MENU_IMAGE = Path(__file__).resolve().parent.parent / "assets" / "images" / "main_cover.webp"


@router.message(CommandStart())
async def start_handler(message: Message) -> None:
    """Регистрирует пользователя и показывает главное меню."""
    user = message.from_user
    if user is None:
        return

    try:
        await register_user(user)

        if message.chat.type in {ChatType.GROUP, ChatType.SUPERGROUP}:
            await message.answer(
                panel(
                    "Игровой центр",
                    "Создавай комнаты, собирай игроков и запускай операции.\n\n"
                    "<b>Выбери действие:</b>",
                ),
                reply_markup=play_menu_keyboard(),
                parse_mode="HTML",
            )
            return

        caption = panel(
            "Главное меню",
            "<b>Выбери действие:</b>\n\n"
            "🎮 Создавай комнаты и играй с друзьями в групповом чате.",
        )
        keyboard = main_menu_keyboard(user.id)

        if MAIN_MENU_IMAGE.is_file():
            await message.answer_photo(
                photo=FSInputFile(MAIN_MENU_IMAGE),
                caption=caption,
                reply_markup=keyboard,
                parse_mode="HTML",
            )
        else:
            logger.error("Main menu cover is missing: %s", MAIN_MENU_IMAGE)
            await message.answer(
                caption + "\n\n" + BOT_WELCOME,
                reply_markup=keyboard,
                parse_mode="HTML",
            )

    except Exception:
        logger.exception("Ошибка при обработке /start для user_id=%s", user.id)
        await message.answer(
            "⚠️ Не удалось открыть главное меню. Попробуй ещё раз немного позже."
        )


@router.message(Command("admin"))
async def admin_command_handler(message: Message) -> None:
    """Открывает административную панель пользователю с соответствующими правами."""
    user = message.from_user
    if user is None:
        return

    from handlers.admin import is_admin
    from keyboards.admin import admin_main_keyboard

    if not await is_admin(user.id):
        await message.answer("⛔ У тебя нет доступа к административной панели.")
        return

    await message.answer(
        panel("Административная панель", "Выбери нужный раздел."),
        reply_markup=admin_main_keyboard(),
        parse_mode="HTML",
    )


@router.message(Command("help"))
async def help_handler(message: Message) -> None:
    """Показывает краткую справку."""
    user_id = message.from_user.id if message.from_user else None
    await message.answer(
        panel(
            "Справка",
            "Используй кнопки главного меню, чтобы:\n"
            "◈ Начать игру\n"
            "◉ Открыть профиль\n"
            "◆ Посмотреть рейтинг\n"
            "▣ Открыть коллекцию\n"
            "◇ Заглянуть в магазин\n"
            "¤ Получить бонусы\n"
            "▤ Обратиться в поддержку",
        ),
        reply_markup=main_menu_keyboard(user_id),
        parse_mode="HTML",
    )



@router.callback_query(F.data == "menu:home")
async def return_to_main_menu(callback: CallbackQuery) -> None:
    """Возвращает пользователя в главное меню, сохраняя исходное сообщение."""
    user = callback.from_user
    caption = panel(
        "Главное меню",
        "<b>Выбери действие:</b>\\n\\n"
        "🎮 Создавай комнаты и играй с друзьями в групповом чате.",
    )
    keyboard = main_menu_keyboard(user.id)

    try:
        if callback.message.photo:
            await callback.message.edit_caption(
                caption=caption,
                reply_markup=keyboard,
                parse_mode="HTML",
            )
        else:
            await callback.message.edit_text(
                text=caption,
                reply_markup=keyboard,
                parse_mode="HTML",
            )
        await callback.answer()
    except Exception:
        logger.exception("Не удалось вернуться в главное меню")
        await callback.answer("Не удалось открыть главное меню.", show_alert=True)
