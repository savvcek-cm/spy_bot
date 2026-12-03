"""
Стартовые команды и приветствие Spy Bot.
"""

import logging

from aiogram import F, Router
from aiogram.filters import CommandStart, Command
from aiogram.types import CallbackQuery, FSInputFile, Message
from aiogram.enums import ChatType
from keyboards.group_game import play_menu_keyboard

from database.users import register_user
from keyboards.main_menu import main_menu_keyboard
from utils.texts import BOT_WELCOME
from pathlib import Path
from services.ui_theme import panel

router = Router(name="start")
MAIN_MENU_IMAGE = Path(__file__).resolve().parent.parent / "assets" / "images" / "photo-pack" / "main_cover.jpg"
logger = logging.getLogger(__name__)


@router.message(CommandStart())
async def start_handler(message: Message):
    """Регистрирует пользователя и показывает главное меню."""
    user = message.from_user
    if user is None:
        return

    try:
        await register_user(user)

        if message.chat.type in {ChatType.GROUP, ChatType.SUPERGROUP}:
            group_caption = (
                "🕵️ <b>Spy Bot — игровой центр</b>\n\n"
                "Создавай публичные комнаты, собирай игроков и начинай игру.\n\n"
                "Выбери действие:"
            )
            if MAIN_MENU_IMAGE.is_file():
                await message.answer_photo(
                    photo=FSInputFile(MAIN_MENU_IMAGE),
                    caption=group_caption,
                    reply_markup=play_menu_keyboard(),
                    parse_mode="HTML",
                )
            else:
                await message.answer(
                    group_caption,
                    reply_markup=play_menu_keyboard(),
                    parse_mode="HTML",
                )
            return

        welcome_caption = (
            BOT_WELCOME + "\n\n"
            "🎮 <b>Играть можно в групповом чате:</b> добавь туда @spyfol_bot "
            "и открой игровой центр командой /start."
        )
        if MAIN_MENU_IMAGE.is_file():
            await message.answer_photo(
                photo=FSInputFile(MAIN_MENU_IMAGE),
                caption=welcome_caption,
                reply_markup=main_menu_keyboard(user.id),
                parse_mode="HTML",
            )
        else:
            await message.answer(
                welcome_caption,
                reply_markup=main_menu_keyboard(user.id),
                parse_mode="HTML",
            )
    except Exception:
        logger.exception("Ошибка при обработке /start для user_id=%s", user.id)
        await message.answer("⚠️ Не удалось открыть главное меню. Попробуй ещё раз позже.")


@router.message(Command("admin"))
async def admin_command_handler(message: Message):
    """Открывает административную панель только в личном чате."""
    user = message.from_user
    if user is None:
        return
    if message.chat.type != ChatType.PRIVATE:
        await message.answer("Админ-панель доступна только в личном чате.")
        return

    from handlers.admin import is_admin
    from keyboards.admin import admin_main_keyboard

    if not await is_admin(user.id):
        await message.answer("⛔ У тебя нет доступа к административной панели.")
        return

    await message.answer(
        "🛡 <b>Административная панель</b>\n\nВыбери нужный раздел.",
        reply_markup=admin_main_keyboard(),
        parse_mode="HTML",
    )


@router.message(Command("help"))
async def help_handler(message: Message):
    await message.answer(
        "🕵️ <b>Spy Bot — игра в шпиона.</b>\n\n"
        "Используй кнопки главного меню, чтобы открыть профиль, рейтинг, "
        "коллекцию, магазин и поддержку.",
        reply_markup=main_menu_keyboard(message.from_user.id if message.from_user else None),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "menu:home")
async def return_to_main_menu(callback: CallbackQuery) -> None:
    user = callback.from_user
    caption = panel("Главное меню", "<b>Выбери действие:</b>\n\n🎮 Создавай комнаты и играй с друзьями в групповом чате.")
    keyboard = main_menu_keyboard(user.id)
    try:
        if callback.message.photo:
            await callback.message.edit_caption(caption=caption, reply_markup=keyboard, parse_mode="HTML")
        else:
            await callback.message.edit_text(text=caption, reply_markup=keyboard, parse_mode="HTML")
        await callback.answer()
    except Exception:
        logger.exception("Could not return to main menu")
        await callback.answer("Не удалось открыть главное меню.", show_alert=True)
