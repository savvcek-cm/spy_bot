"""Клавиатуры административной панели Spy Bot.

Публично доступны только разделы, подключённые к действующим обработчикам.
"""
from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder


def admin_main_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    sections = [
        ("◉ Игроки", "admin:players"),
        ("▥ Поддержка", "admin:support"),
        ("▤ Статистика", "admin:statistics"),
        ("▦ Персонал", "admin:staff"),
        ("◇ Платежи", "admin:payments"),
        ("✧ Промокоды", "admin:promocodes"),
        ("⌁ Баг-репорты", "adminbugs:list"),
        ("◌ Beta / Test", "admin:beta"),
        ("⚙ Функции", "admin:features"),
        ("▣ Резервные копии", "admin:backups"),
        ("≡ Журнал действий", "audit:view"),
        ("← Главное меню", "menu:home"),
    ]
    for title, callback in sections:
        builder.button(text=title, callback_data=callback)
    builder.adjust(2, 2, 2, 1, 1)
    return builder.as_markup()


def admin_back_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="← Назад", callback_data="admin:main")
    return builder.as_markup()
