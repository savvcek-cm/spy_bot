"""Главное меню Spy Bot с callback-маршрутами, которые реально существуют."""
from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from config import OWNER_ID


def main_menu_keyboard(user_id: int | None = None) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    # Каждый callback ниже имеет зарегистрированный обработчик.
    builder.button(text="◈ Играть", callback_data="menu:play")
    builder.button(text="◉ Профиль", callback_data="menu:profile")
    builder.button(text="◇ Магазин", callback_data="menu:shop")
    builder.button(text="¤ Кошелёк", callback_data="payments:menu")
    builder.button(text="⚙ Настройки", callback_data="menu:settings")
    builder.button(text="▤ Поддержка", callback_data="menu:support")

    if OWNER_ID > 0 and user_id == OWNER_ID:
        builder.button(text="▦ Админ-панель", callback_data="menu:admin")

    builder.adjust(2, 2, 2, 1)
    return builder.as_markup()


def back_to_menu_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="◂ Назад в меню", callback_data="menu:home")
    return builder.as_markup()


def cancel_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="× Отмена", callback_data="menu:cancel")
    return builder.as_markup()
