"""
Административная панель баг-репортов Spy Bot.
Доступ определяется разрешением bugs.view.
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
from services.bug_reports import (
    get_bug_reports,
    get_bug_report,
    update_bug_status,
    assign_bug_report,
)

logger = logging.getLogger(__name__)

router = Router(name="admin_bugs")


def bug_list_keyboard(reports):
    rows = []

    for report in reports:
        rows.append([
            InlineKeyboardButton(
                text=(
                    f"#{report['id']} — "
                    f"{report['status']}"
                ),
                callback_data=f"adminbugs:view:{report['id']}",
            )
        ])

    rows.append([
        InlineKeyboardButton(
            text="🔄 Обновить",
            callback_data="adminbugs:list",
        )
    ])

    return InlineKeyboardMarkup(inline_keyboard=rows)


def bug_actions_keyboard(report_id: int):
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🔄 В работу",
                    callback_data=f"adminbugs:status:{report_id}:in_progress",
                )
            ],
            [
                InlineKeyboardButton(
                    text="🧪 На проверку",
                    callback_data=f"adminbugs:status:{report_id}:testing",
                )
            ],
            [
                InlineKeyboardButton(
                    text="✅ Исправлено",
                    callback_data=f"adminbugs:status:{report_id}:fixed",
                )
            ],
            [
                InlineKeyboardButton(
                    text="❌ Отклонить",
                    callback_data=f"adminbugs:status:{report_id}:rejected",
                )
            ],
            [
                InlineKeyboardButton(
                    text="⬅️ К списку",
                    callback_data="adminbugs:list",
                )
            ],
        ]
    )


async def check_access(callback: CallbackQuery) -> bool:
    try:
        allowed = await has_permission(
            callback.from_user.id,
            "bugs.view",
        )
        if not allowed:
            await callback.answer(
                "⛔ Недостаточно прав.",
                show_alert=True,
            )
        return allowed
    except Exception:
        logger.exception("Ошибка проверки доступа к баг-репортам")
        await callback.answer(
            "Не удалось проверить права.",
            show_alert=True,
        )
        return False


@router.callback_query(F.data == "adminbugs:list")
async def show_bug_reports(callback: CallbackQuery):
    if not await check_access(callback):
        return

    try:
        reports = await get_bug_reports(limit=30)

        if not reports:
            await callback.message.edit_text(
                "🐛 Новых баг-репортов пока нет."
            )
        else:
            await callback.message.edit_text(
                "🐛 **Баг-репорты**\n\n"
                "Выбери обращение для просмотра:",
                reply_markup=bug_list_keyboard(reports),
                parse_mode="Markdown",
            )

    except Exception:
        logger.exception("Ошибка загрузки баг-репортов")
        await callback.answer(
            "Не удалось загрузить список.",
            show_alert=True,
        )
        return

    await callback.answer()


@router.callback_query(F.data.startswith("adminbugs:view:"))
async def view_bug_report(callback: CallbackQuery):
    if not await check_access(callback):
        return

    try:
        report_id = int(callback.data.rsplit(":", 1)[-1])
        report = await get_bug_report(report_id)

        if not report:
            await callback.answer(
                "Баг-репорт не найден.",
                show_alert=True,
            )
            return

        text = (
            f"🐛 **Баг-репорт #{report['id']}**\n\n"
            f"Игрок: `{report['user_id']}`\n"
            f"Статус: {report['status']}\n"
            f"Среда: {report['environment']}\n\n"
            f"Описание:\n{report['description']}"
        )

        await callback.message.edit_text(
            text,
            reply_markup=bug_actions_keyboard(report_id),
            parse_mode="Markdown",
        )

    except (ValueError, TypeError):
        await callback.answer("Некорректный номер.", show_alert=True)
        return
    except Exception:
        logger.exception("Ошибка просмотра баг-репорта")
        await callback.answer(
            "Не удалось открыть баг-репорт.",
            show_alert=True,
        )
        return

    await callback.answer()


@router.callback_query(F.data.startswith("adminbugs:status:"))
async def change_bug_status(callback: CallbackQuery):
    if not await check_access(callback):
        return

    try:
        _, _, report_id, status = callback.data.split(":", 3)
        report_id = int(report_id)

        allowed_statuses = {
            "in_progress",
            "testing",
            "fixed",
            "rejected",
        }

        if status not in allowed_statuses:
            raise ValueError("Недопустимый статус")

        can_manage = await has_permission(
            callback.from_user.id,
            "bugs.manage",
        )

        if not can_manage:
            await callback.answer(
                "⛔ Нет разрешения bugs.manage.",
                show_alert=True,
            )
            return

        await update_bug_status(
            report_id=report_id,
            status=status,
            staff_id=callback.from_user.id,
        )

        await callback.answer("Статус обновлён.")

        report = await get_bug_report(report_id)

        if report:
            await callback.message.edit_text(
                f"🐛 **Баг-репорт #{report_id}**\n\n"
                f"Игрок: `{report['user_id']}`\n"
                f"Статус: {report['status']}\n\n"
                f"Описание:\n{report['description']}",
                reply_markup=bug_actions_keyboard(report_id),
                parse_mode="Markdown",
            )

    except (ValueError, TypeError):
        await callback.answer("Некорректные данные.", show_alert=True)
    except Exception:
        logger.exception("Ошибка изменения статуса баг-репорта")
        await callback.answer(
            "Не удалось изменить статус.",
            show_alert=True,
        )
