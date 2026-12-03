import logging

from aiogram import F, Router
from aiogram.types import CallbackQuery

from database.users import get_user_profile, set_profile_privacy
from keyboards.main_menu import main_menu_keyboard
from keyboards.settings import (
    settings_keyboard,
    privacy_keyboard,
    notifications_keyboard,
    game_settings_keyboard,
    language_keyboard,
)

router = Router(name="settings")
logger = logging.getLogger(__name__)


@router.callback_query(F.data == "menu:settings")
async def open_settings(callback: CallbackQuery):
    await callback.message.edit_text(
        "⚙️ <b>Настройки</b>\n\nВыбери нужный раздел.",
        reply_markup=settings_keyboard(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "settings:profile")
async def settings_profile(callback: CallbackQuery):
    await callback.message.edit_text(
        "Открой профиль, чтобы изменить никнейм и описание.",
        reply_markup=main_menu_keyboard(),
    )
    await callback.answer()


@router.callback_query(F.data == "settings:privacy")
async def open_privacy_settings(callback: CallbackQuery):
    try:
        profile = await get_user_profile(callback.from_user.id)
        is_private = bool(profile["is_private"]) if profile else False
        await callback.message.edit_text(
            "🔒 <b>Приватность</b>\n\n"
            f"Сейчас профиль {'приватный' if is_private else 'открытый'}.",
            reply_markup=privacy_keyboard(is_private),
            parse_mode="HTML",
        )
        await callback.answer()
    except Exception:
        logger.exception("Ошибка открытия приватности")
        await callback.answer("Не удалось открыть настройки.", show_alert=True)


@router.callback_query(F.data == "settings:privacy:toggle")
async def toggle_privacy(callback: CallbackQuery):
    try:
        profile = await get_user_profile(callback.from_user.id)
        if not profile:
            await callback.answer("Профиль не найден.", show_alert=True)
            return

        new_value = not bool(profile["is_private"])
        await set_profile_privacy(callback.from_user.id, new_value)

        await callback.message.edit_text(
            "🔒 <b>Приватность</b>\n\n"
            f"Профиль теперь {'приватный' if new_value else 'открытый'}.",
            reply_markup=privacy_keyboard(new_value),
            parse_mode="HTML",
        )
        await callback.answer("Настройка сохранена.")
    except Exception:
        logger.exception("Ошибка изменения приватности")
        await callback.answer("Не удалось изменить настройку.", show_alert=True)


@router.callback_query(F.data == "settings:notifications")
async def open_notifications(callback: CallbackQuery):
    await callback.message.edit_text(
        "🔔 <b>Уведомления</b>\n\n"
        "Персональное управление уведомлениями пока не подключено.",
        reply_markup=notifications_keyboard(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "settings:game")
async def open_game_settings(callback: CallbackQuery):
    await callback.message.edit_text(
        "🎮 <b>Игровые настройки</b>\n\n"
        "Выбери раздел. Сохранение предпочтений будет подключено отдельно.",
        reply_markup=game_settings_keyboard(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("settings:game:"))
async def game_setting_placeholder(callback: CallbackQuery):
    option = callback.data.rsplit(":", 1)[1]
    if option not in {"mode", "locations"}:
        await callback.answer("Неизвестная настройка.", show_alert=True)
        return

    await callback.answer(
        "Эта настройка пока не сохраняется.",
        show_alert=True,
    )


@router.callback_query(F.data == "settings:language")
async def open_language_settings(callback: CallbackQuery):
    await callback.message.edit_text(
        "🌐 <b>Язык интерфейса</b>\n\nВыбери язык:",
        reply_markup=language_keyboard(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("settings:language:"))
async def choose_language(callback: CallbackQuery):
    language = callback.data.rsplit(":", 1)[1]
    if language not in {"ru", "en"}:
        await callback.answer("Неизвестный язык.", show_alert=True)
        return

    if language == "en":
        await callback.answer(
            "Английский интерфейс ещё не подключён.",
            show_alert=True,
        )
    else:
        await callback.answer("У тебя уже выбран русский язык.")


@router.callback_query(F.data.in_({"settings:back", "settings:privacy:back"}))
async def settings_back(callback: CallbackQuery):
    await callback.message.edit_text(
        "⚙️ <b>Настройки</b>",
        reply_markup=settings_keyboard(),
        parse_mode="HTML",
    )
    await callback.answer()
