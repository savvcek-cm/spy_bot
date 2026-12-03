"""
Клавиатуры пользовательской поддержки Spy Bot.
"""

from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder


def support_main_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    builder.button(
        text="🎫 Создать обращение",
        callback_data="support:create",
    )
    builder.button(
        text="📂 Мои обращения",
        callback_data="support:my_tickets",
    )
    builder.button(
        text="📖 Частые вопросы",
        callback_data="support:faq",
    )
    builder.button(
        text="⬅️ Главное меню",
        callback_data="menu:home",
    )

    builder.adjust(1)
    return builder.as_markup()


def support_categories_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    categories = [
        ("💳 Оплата", "payment"),
        ("🛒 Покупка", "purchase"),
        ("🐞 Ошибка", "bug"),
        ("⚠️ Жалоба", "complaint"),
        ("👤 Аккаунт", "account"),
        ("❓ Вопрос", "question"),
        ("📦 Другое", "other"),
    ]

    for title, category in categories:
        builder.button(
            text=title,
            callback_data=f"support:category:{category}",
        )

    builder.button(
        text="❌ Отмена",
        callback_data="support:cancel",
    )

    builder.adjust(2, 2, 2, 1, 1)
    return builder.as_markup()


def ticket_actions_keyboard(
    ticket_id: int,
    status: str,
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    if status not in {"resolved", "closed"}:
        builder.button(
            text="✉️ Ответить",
            callback_data=f"support:reply:{ticket_id}",
        )
        builder.button(
            text="🔒 Закрыть обращение",
            callback_data=f"support:close:{ticket_id}",
        )

    builder.button(
        text="📜 История обращения",
        callback_data=f"support:history:{ticket_id}",
    )
    builder.button(
        text="⬅️ К моим обращениям",
        callback_data="support:my_tickets",
    )

    builder.adjust(1)
    return builder.as_markup()


def ticket_list_keyboard(
    tickets: list[dict],
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    for ticket in tickets[:10]:
        ticket_id = int(ticket["id"])
        status = str(ticket.get("status", "new"))

        status_icons = {
            "new": "🆕",
            "in_progress": "🛠",
            "waiting": "⏳",
            "resolved": "✅",
            "closed": "🔒",
        }

        icon = status_icons.get(status, "🎫")

        builder.button(
            text=f"{icon} Обращение №{ticket_id}",
            callback_data=f"support:ticket:{ticket_id}",
        )

    builder.button(
        text="⬅️ Назад",
        callback_data="menu:support",
    )

    builder.adjust(1)
    return builder.as_markup()


def cancel_support_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    builder.button(
        text="❌ Отменить",
        callback_data="support:cancel",
    )

    return builder.as_markup()
