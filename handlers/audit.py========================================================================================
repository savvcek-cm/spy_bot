"""
Просмотр журнала действий администрации Spy Bot.
"""

from __future__ import annotations

import logging

from aiogram import Router, F
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)

from database.permissions import has_permission
from services.audit import get_audit_logs

logger = logging.getLogger(__name__)

router = Router(name="audit")


def audit_keyboard(offset: int = 0) -> InlineKeyboardMarkup:
    buttons = []

    if offset > 0:
        buttons.append(
            InlineKeyboardButton(
                text="⬅️ Назад",
                callback_data=f"audit:page:{max(0, offset - 10)}",
            )
        )

    buttons.append(
        InlineKeyboardButton(
            text="➡️ Далее",
            callback_data=f"audit:page:{offset + 10}",
        )
    )

    return InlineKeyboardMarkup(
        inline_keyboard=[
            buttons,
            [
                InlineKeyboardButton(
                    text="🔄 Обновить",
                    callback_data=f"audit:page:{offset}",
                )
            ],
        ]
    )


async def show_audit(
    callback: CallbackQuery,
    offset: int = 0,
) -> None:
    try:
        allowed = await has_permission(
            callback.from_user.id,
            "audit.view",
        )

        if not allowed:
            await callback.answer(
                "У тебя нет доступа к журналу.",
                show_alert=True,
            )
            return

        logs = await get_audit_logs(
            limit=10,
            offset=offset,
        )

        if not logs:
            text = "📋 Журнал действий пуст."
        else:
            lines = ["📋 **Журнал действий администрации**"]

            for entry in logs:
                log_id = entry.get("id", "?")
                actor = (
                    entry.get("actor_id")
                    or entry.get("executor_id")
                    or entry.get("user_id")
                    or "?"
                )
                action = (
                    entry.get("action")
                    or entry.get("action_type")
                    or "Действие"
                )
                result = (
                    entry.get("result")
                    or entry.get("status")
                    or "не указан"
                )
                created = (
                    entry.get("created_at")
                    or entry.get("timestamp")
                    or "время неизвестно"
                )

                lines.append(
                    f"\n**#{log_id}** | {action}\n"
                    f"Сотрудник: `{actor}`\n"
                    f"Результат: {result}\n"
                    f"Время: {created}"
                )

            text = "\n".join(lines)

        await callback.message.edit_text(
            text,
            parse_mode="Markdown",
            reply_markup=audit_keyboard(offset),
        )
        await callback.answer()

    except Exception:
        logger.exception("Ошибка просмотра журнала аудита")
        await callback.answer(
            "Не удалось загрузить журнал.",
            show_alert=True,
        )


@router.callback_query(F.data == "audit:view")
async def audit_view(callback: CallbackQuery):
    await show_audit(callback)


@router.callback_query(F.data.startswith("audit:page:"))
async def audit_page(callback: CallbackQuery):
    try:
        offset = int(callback.data.rsplit(":", 1)[-1])

        if offset < 0:
            raise ValueError

    except (ValueError, TypeError):
        await callback.answer("Некорректная страница.", show_alert=True)
        return

    await show_audit(callback, offset)
