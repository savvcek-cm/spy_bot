"""
Обработчик баг-репортов Spy Bot.
"""

from __future__ import annotations

import logging

from aiogram import Router, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)

from services.bug_reports import create_bug_report

logger = logging.getLogger(__name__)

router = Router(name="bug_reports")


class BugReportStates(StatesGroup):
    waiting_description = State()


def bug_report_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🐛 Сообщить об ошибке",
                    callback_data="bugs:report",
                )
            ],
            [
                InlineKeyboardButton(
                    text="❌ Отмена",
                    callback_data="bugs:cancel",
                )
            ],
        ]
    )


@router.message(Command("bug"))
async def bug_command(
    message: Message,
    state: FSMContext,
) -> None:
    await state.clear()
    await message.answer(
        "🐛 **Сообщение об ошибке**\n\n"
        "Помоги нам улучшить Spy Bot!\n"
        "Нажми кнопку ниже, чтобы описать проблему.",
        reply_markup=bug_report_keyboard(),
        parse_mode="Markdown",
    )


@router.callback_query(F.data == "bugs:report")
async def start_bug_report(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    await state.set_state(BugReportStates.waiting_description)

    await callback.message.answer(
        "Опиши ошибку как можно подробнее.\n\n"
        "Напиши, что произошло и как повторить проблему."
    )

    await callback.answer()


@router.callback_query(F.data == "bugs:cancel")
async def cancel_bug_report(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    await state.clear()

    if callback.message:
        await callback.message.edit_text(
            "Отправка сообщения об ошибке отменена."
        )

    await callback.answer("Отменено")


@router.message(BugReportStates.waiting_description)
async def receive_bug_description(
    message: Message,
    state: FSMContext,
) -> None:
    description = (message.text or "").strip()

    if not description:
        await message.answer("Отправь описание обычным текстом.")
        return

    if len(description) < 10:
        await message.answer(
            "Опиши проблему подробнее — минимум 10 символов."
        )
        return

    if len(description) > 4000:
        await message.answer(
            "Описание слишком длинное. Максимум 4000 символов."
        )
        return

    try:
        report_id = await create_bug_report(
            user_id=message.from_user.id,
            description=description,
        )

        await state.clear()

        await message.answer(
            f"✅ Баг-репорт отправлен!\n\n"
            f"Номер обращения: #{report_id}\n"
            "Спасибо за помощь в развитии Spy Bot!"
        )

    except Exception:
        logger.exception("Не удалось создать баг-репорт")

        await message.answer(
            "Не удалось отправить сообщение. "
            "Попробуй немного позже."
        )
