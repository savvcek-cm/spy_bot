"""
Главное меню Spy Bot.
Кнопка административной панели показывается владельцу.
"""

from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from config import OWNER_ID


def main_menu_keyboard(user_id: int | None = None) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    builder.button(text="🎮 Играть", callback_data="menu:play")
    builder.button(text="👤 Профиль", callback_data="menu:profile")
    builder.button(text="🏆 Рейтинг", callback_data="menu:leaderboard")
    builder.button(text="🎒 Коллекция", callback_data="menu:collection")
    builder.button(text="🪙 Магазин", callback_data="menu:shop")
    builder.button(text="🎁 Бонусы", callback_data="menu:bonuses")
    builder.button(text="⚙️ Настройки", callback_data="menu:settings")
    builder.button(text="🆘 Поддержка", callback_data="menu:support")

    # The owner gets a visible entry point; all actions are re-authorized
    # inside handlers/admin.py and are never trusted from the keyboard.
    if OWNER_ID > 0 and (user_id is None or user_id == OWNER_ID):
        builder.button(text="🛡 Админ-панель", callback_data="menu:admin")

    builder.adjust(2, 2, 2, 2, 1)
    return builder.as_markup()


def back_to_menu_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="⬅️ Главное меню", callback_data="menu:home")
    return builder.as_markup()


def cancel_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="❌ Отмена", callback_data="menu:cancel")
    return builder.as_markup()
