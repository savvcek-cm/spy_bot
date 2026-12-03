"""
Главное меню Spy Bot.
"""

from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder


def main_menu_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    builder.button(
        text="🎮 Играть",
        callback_data="menu:play",
    )
    builder.button(
        text="👤 Профиль",
        callback_data="menu:profile",
    )
    builder.button(
        text="🏆 Рейтинг",
        callback_data="menu:leaderboard",
    )
    builder.button(
        text="🎒 Коллекция",
        callback_data="menu:collection",
    )
    builder.button(
        text="🪙 Магазин",
        callback_data="menu:shop",
    )
    builder.button(
        text="🎁 Бонусы",
        callback_data="menu:bonuses",
    )
    builder.button(
        text="⚙️ Настройки",
        callback_data="menu:settings",
    )
    builder.button(
        text="🆘 Поддержка",
        callback_data="menu:support",
    )

    builder.adjust(2, 2, 2, 2)

    return builder.as_markup()


def back_to_menu_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(
        text="⬅️ Главное меню",
        callback_data="menu:home",
    )
    return builder.as_markup()


def cancel_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(
        text="❌ Отмена",
        callback_data="menu:cancel",
    )
    return builder.as_markup()
