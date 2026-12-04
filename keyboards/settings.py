from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder


def settings_keyboard() -> InlineKeyboardMarkup:
    """Expose only settings that are currently persisted and functional."""
    builder = InlineKeyboardBuilder()
    builder.button(text="◉ Профиль", callback_data="settings:profile")
    builder.button(text="◇ Приватность", callback_data="settings:privacy")
    builder.button(text="← Главное меню", callback_data="settings:back")
    builder.adjust(1)
    return builder.as_markup()


def privacy_keyboard(is_private: bool = False) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(
        text="◉ Сделать профиль открытым" if is_private else "◉ Сделать профиль приватным",
        callback_data="settings:privacy:toggle",
    )
    builder.button(text="← Назад", callback_data="settings:back")
    builder.adjust(1)
    return builder.as_markup()
