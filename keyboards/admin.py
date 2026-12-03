"""Клавиатуры административной панели Spy Bot.

В меню оставлены только разделы с реально зарегистрированными обработчиками.
"""
from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder


def admin_main_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    sections = [
        ("👥 Игроки", "admin:players"),
        ("🎫 Поддержка", "admin:support"),
        ("📊 Статистика", "admin:statistics"),
        ("🛡 Персонал", "admin:staff"),
        ("💳 Платежи", "admin:payments"),
        ("🎟 Промокоды", "admin:promocodes"),
        ("🐞 Баг-репорты", "adminbugs:list"),
        ("🧪 Beta / Test", "admin:beta"),
        ("⚙️ Функции", "admin:features"),
        ("📦 Резервные копии", "admin:backups"),
        ("📜 Журнал действий", "audit:view"),
        ("⬅️ Главное меню", "menu:home"),
    ]
    for title, callback in sections:
        builder.button(text=title, callback_data=callback)
    builder.adjust(2, 2, 2, 1, 1)
    return builder.as_markup()


def admin_back_keyboard(section: str = "main") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="⬅️ Назад", callback_data="admin:main")
    return builder.as_markup()


def player_actions_keyboard(user_id: int, is_banned: bool = False, is_blocked: bool = False) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="📋 Профиль игрока", callback_data=f"admin:player:view:{user_id}")
    builder.button(text="📊 Статистика", callback_data=f"admin:player:stats:{user_id}")
    builder.button(text="🏷 Управление префиксом", callback_data=f"admin:prefix:{user_id}")
    builder.button(text="⬅️ К игрокам", callback_data="admin:players")
    builder.adjust(1)
    return builder.as_markup()


def staff_management_keyboard(user_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="➕ Назначить роль", callback_data=f"admin:staff:grant:{user_id}")
    builder.button(text="➖ Снять роль", callback_data=f"admin:staff:revoke:{user_id}")
    builder.button(text="🔑 Разрешения", callback_data=f"admin:staff:permissions:{user_id}")
    builder.button(text="⬅️ К персоналу", callback_data="admin:staff")
    builder.adjust(1)
    return builder.as_markup()


def staff_role_keyboard(user_id: int, allowed_roles: list[str], action: str = "grant") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for role in allowed_roles:
        builder.button(text=f"🛡 {role}", callback_data=f"admin:staff:{action}:{user_id}:{role}")
    builder.button(text="⬅️ Назад", callback_data=f"admin:staff:user:{user_id}")
    builder.adjust(2)
    return builder.as_markup()


def confirmation_keyboard(action: str, target_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Подтвердить", callback_data=f"admin:confirm:{action}:{target_id}")
    builder.button(text="❌ Отмена", callback_data="admin:main")
    builder.adjust(2)
    return builder.as_markup()


def ticket_actions_keyboard(ticket_id: int, status: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    if status not in {"resolved", "closed"}:
        builder.button(text="✉️ Ответить", callback_data=f"admin:ticket:reply:{ticket_id}")
        builder.button(text="👤 Назначить себя", callback_data=f"admin:ticket:assign:{ticket_id}")
        builder.button(text="⏳ Ожидание", callback_data=f"admin:ticket:waiting:{ticket_id}")
        builder.button(text="✅ Решено", callback_data=f"admin:ticket:resolve:{ticket_id}")
    builder.button(text="📜 История", callback_data=f"admin:ticket:history:{ticket_id}")
    builder.button(text="⬅️ К обращениям", callback_data="admin:support")
    builder.adjust(1)
    return builder.as_markup()


def payment_actions_keyboard(payment_id: int, status: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    if status == "pending":
        builder.button(text="✅ Подтвердить оплату", callback_data=f"admin:payment:approve:{payment_id}")
        builder.button(text="❌ Отклонить", callback_data=f"admin:payment:reject:{payment_id}")
    builder.button(text="📜 История платежа", callback_data=f"admin:payment:history:{payment_id}")
    builder.button(text="⬅️ К платежам", callback_data="admin:payments")
    builder.adjust(1)
    return builder.as_markup()
