from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder


def settings_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="👤 Профиль", callback_data="settings:profile")
    builder.button(text="🔒 Приватность", callback_data="settings:privacy")
    builder.button(text="🔔 Уведомления", callback_data="settings:notifications")
    builder.button(text="🎮 Игровые настройки", callback_data="settings:game")
    builder.button(text="🌐 Язык", callback_data="settings:language")
    builder.button(text="⬅️ Главное меню", callback_data="settings:back")
    builder.adjust(1)
    return builder.as_markup()


def privacy_keyboard(is_private: bool = False) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(
        text="🔓 Сделать профиль открытым" if is_private else "🔒 Сделать профиль приватным",
        callback_data="settings:privacy:toggle",
    )
    builder.button(text="⬅️ Назад", callback_data="settings:back")
    builder.adjust(1)
    return builder.as_markup()


def notifications_keyboard(enabled: bool = True) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="⬅️ Назад", callback_data="settings:back")
    builder.adjust(1)
    return builder.as_markup()


def game_settings_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="🎭 Предпочитаемый режим", callback_data="settings:game:mode")
    builder.button(text="🗺 Предпочитаемые локации", callback_data="settings:game:locations")
    builder.button(text="⬅️ Назад", callback_data="settings:back")
    builder.adjust(1)
    return builder.as_markup()


def language_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="🇷🇺 Русский", callback_data="settings:language:ru")
    builder.button(text="🇬🇧 English", callback_data="settings:language:en")
    builder.button(text="⬅️ Назад", callback_data="settings:back")
    builder.adjust(2, 1)
    return builder.as_markup()
