import logging

from aiogram import F, Router
from aiogram.types import CallbackQuery

from database.users import get_user_profile, set_profile_privacy
from keyboards.profile import profile_keyboard
from keyboards.settings import settings_keyboard, privacy_keyboard

router = Router(name="settings")
logger = logging.getLogger(__name__)


@router.callback_query(F.data == "menu:settings")
async def open_settings(callback: CallbackQuery) -> None:
    await callback.message.edit_text(
        "⚙️ <b>Настройки</b>\\n\\nВыбери нужный раздел.",
        reply_markup=settings_keyboard(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "settings:profile")
async def settings_profile(callback: CallbackQuery) -> None:
    await callback.message.edit_text(
        "👤 <b>Твой профиль</b>\\n\\nВыбери действие:",
        reply_markup=profile_keyboard(callback.from_user.id),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "settings:privacy")
async def open_privacy_settings(callback: CallbackQuery) -> None:
    try:
        profile = await get_user_profile(callback.from_user.id)
        is_private = bool(profile["is_private"]) if profile else False
        await callback.message.edit_text(
            "🔒 <b>Приватность</b>\\n\\n"
            f"Сейчас профиль {'приватный' if is_private else 'открытый'}.",
            reply_markup=privacy_keyboard(is_private),
            parse_mode="HTML",
        )
        await callback.answer()
    except Exception:
        logger.exception("Ошибка открытия приватности")
        await callback.answer("Не удалось открыть настройки.", show_alert=True)


@router.callback_query(F.data == "settings:privacy:toggle")
async def toggle_privacy(callback: CallbackQuery) -> None:
    try:
        profile = await get_user_profile(callback.from_user.id)
        if not profile:
            await callback.answer("Профиль не найден.", show_alert=True)
            return

        new_value = not bool(profile["is_private"])
        await set_profile_privacy(callback.from_user.id, new_value)

        await callback.message.edit_text(
            "🔒 <b>Приватность</b>\\n\\n"
            f"Профиль теперь {'приватный' if new_value else 'открытый'}.",
            reply_markup=privacy_keyboard(new_value),
            parse_mode="HTML",
        )
        await callback.answer("Настройка сохранена.")
    except Exception:
        logger.exception("Ошибка изменения приватности")
        await callback.answer("Не удалось изменить настройку.", show_alert=True)


@router.callback_query(F.data.in_({
    "settings:notifications",
    "settings:game",
    "settings:language",
}))
async def unavailable_legacy_settings(callback: CallbackQuery) -> None:
    """Gracefully handle old Telegram messages with retired settings buttons."""
    await callback.answer(
        "Этот раздел пока недоступен и убран из актуального меню.",
        show_alert=True,
    )


@router.callback_query(F.data.startswith("settings:game:"))
async def unavailable_legacy_game_setting(callback: CallbackQuery) -> None:
    await callback.answer(
        "Игровые предпочтения пока не сохраняются.",
        show_alert=True,
    )


@router.callback_query(F.data.startswith("settings:language:"))
async def unavailable_legacy_language_setting(callback: CallbackQuery) -> None:
    await callback.answer(
        "Сейчас доступен только русский интерфейс.",
        show_alert=True,
    )


@router.callback_query(F.data.in_({"settings:back", "settings:privacy:back"}))
async def settings_back(callback: CallbackQuery) -> None:
    await callback.message.edit_text(
        "⚙️ <b>Настройки</b>",
        reply_markup=settings_keyboard(),
        parse_mode="HTML",
    )
    await callback.answer()
