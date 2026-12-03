"""
Обработчик системы поддержки Spy Bot.
"""

from __future__ import annotations

import logging

from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)

from services.support import (
    create_ticket,
    get_user_tickets,
    get_ticket,
)

logger = logging.getLogger(__name__)

router = Router(name="support")


CATEGORIES = {
    "payment": "💳 Оплата",
    "purchase": "🛒 Покупки",
    "bug": "🐛 Ошибка",
    "complaint": "⚠️ Жалоба",
    "account": "👤 Аккаунт",
    "question": "❓ Вопрос",
    "other": "📩 Другое",
}


class SupportStates(StatesGroup):
    waiting_subject = State()
    waiting_message = State()


def support_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="📝 Создать обращение",
                    callback_data="support:create",
                )
            ],
            [
                InlineKeyboardButton(
                    text="📂 Мои обращения",
                    callback_data="support:my_tickets",
                )
            ],
        ]
    )


def categories_keyboard() -> InlineKeyboardMarkup:
    rows = []

    for category, title in CATEGORIES.items():
        rows.append([
            InlineKeyboardButton(
                text=title,
                callback_data=f"support:category:{category}",
            )
        ])

    rows.append([
        InlineKeyboardButton(
            text="❌ Отмена",
            callback_data="support:cancel",
        )
    ])

    return InlineKeyboardMarkup(inline_keyboard=rows)


def cancel_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="❌ Отмена",
                    callback_data="support:cancel",
                )
            ]
        ]
    )


@router.message(F.text == "🆘 Поддержка")
async def support_menu(message: Message, state: FSMContext):
    await state.clear()

    await message.answer(
        "🆘 **Центр поддержки Spy Bot**\n\n"
        "Здесь ты можешь обратиться к нашей команде.\n"
        "Выбери нужный раздел:",
        reply_markup=support_keyboard(),
        parse_mode="Markdown",
    )


@router.callback_query(F.data == "support:create")
async def create_ticket_start(
    callback: CallbackQuery,
    state: FSMContext,
):
    await state.clear()

    await callback.message.edit_text(
        "Выбери категорию обращения:",
        reply_markup=categories_keyboard(),
    )

    await callback.answer()


@router.callback_query(F.data.startswith("support:category:"))
async def choose_category(
    callback: CallbackQuery,
    state: FSMContext,
):
    category = callback.data.split(":")[-1]

    if category not in CATEGORIES:
        await callback.answer("Неизвестная категория.", show_alert=True)
        return

    await state.update_data(category=category)
    await state.set_state(SupportStates.waiting_subject)

    await callback.message.answer(
        "Напиши краткую тему обращения:",
        reply_markup=cancel_keyboard(),
    )

    await callback.answer()


@router.message(SupportStates.waiting_subject)
async def receive_subject(
    message: Message,
    state: FSMContext,
):
    subject = (message.text or "").strip()

    if not subject or len(subject) < 3:
        await message.answer("Тема должна содержать минимум 3 символа.")
        return

    if len(subject) > 120:
        await message.answer("Тема слишком длинная. Максимум 120 символов.")
        return

    await state.update_data(subject=subject)
    await state.set_state(SupportStates.waiting_message)

    await message.answer(
        "Теперь подробно опиши свою проблему:",
        reply_markup=cancel_keyboard(),
    )


@router.message(SupportStates.waiting_message)
async def receive_ticket_message(
    message: Message,
    state: FSMContext,
):
    text = (message.text or "").strip()

    if len(text) < 10:
        await message.answer("Опиши проблему подробнее — минимум 10 символов.")
        return

    if len(text) > 4000:
        await message.answer("Сообщение слишком длинное. Максимум 4000 символов.")
        return

    data = await state.get_data()

    try:
        ticket_id = await create_ticket(
            user_id=message.from_user.id,
            category=data["category"],
            subject=data["subject"],
            message=text,
        )

        await state.clear()

        await message.answer(
            f"✅ Обращение успешно создано!\n\n"
            f"Номер: #{ticket_id}\n"
            f"Категория: {CATEGORIES[data['category']]}\n"
            "Сотрудник поддержки ответит тебе в этом обращении."
        )

    except Exception:
        logger.exception("Ошибка создания обращения")

        await message.answer(
            "Не удалось создать обращение. Попробуй позже."
        )


@router.callback_query(F.data == "support:my_tickets")
async def show_my_tickets(callback: CallbackQuery):
    try:
        tickets = await get_user_tickets(callback.from_user.id)

        if not tickets:
            await callback.message.edit_text(
                "У тебя пока нет обращений.",
                reply_markup=support_keyboard(),
            )
            await callback.answer()
            return

        lines = ["📂 **Твои обращения:**"]

        for ticket in tickets[:15]:
            ticket_id = ticket["id"]
            subject = ticket["subject"]
            status = ticket["status"]

            lines.append(
                f"\n#{ticket_id} — {subject}\n"
                f"Статус: {status}"
            )

        await callback.message.edit_text(
            "\n".join(lines),
            parse_mode="Markdown",
            reply_markup=support_keyboard(),
        )

    except Exception:
        logger.exception("Ошибка получения обращений")
        await callback.answer(
            "Не удалось загрузить обращения.",
            show_alert=True,
        )
        return

    await callback.answer()


@router.callback_query(F.data == "support:cancel")
async def cancel_support(
    callback: CallbackQuery,
    state: FSMContext,
):
    await state.clear()

    if callback.message:
        await callback.message.edit_text(
            "Создание обращения отменено.",
            reply_markup=support_keyboard(),
        )

    await callback.answer("Отменено")
