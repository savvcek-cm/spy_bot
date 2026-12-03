"""
Управление префиксами игроков Spy Bot.
Только OWNER может назначать и снимать префиксы.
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

from services.owner import is_owner
from services.prefixes import set_user_prefix, remove_user_prefix

logger = logging.getLogger(__name__)

router = Router(name="prefixes")


class PrefixStates(StatesGroup):
    waiting_user_id = State()
    waiting_prefix = State()
    waiting_remove_id = State()


def owner_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="➕ Назначить префикс",
                    callback_data="prefix:set",
                )
            ],
            [
                InlineKeyboardButton(
                    text="➖ Снять префикс",
                    callback_data="prefix:remove",
                )
            ],
        ]
    )


@router.message(F.text == "🏷 Префиксы")
async def prefix_menu(message: Message, state: FSMContext):
    await state.clear()

    if not is_owner(message.from_user.id):
        await message.answer("⛔ Доступ только для владельца.")
        return

    await message.answer(
        "🏷 **Управление префиксами**\n\n"
        "Префикс отображается рядом с именем игрока "
        "и не предоставляет дополнительных прав.",
        reply_markup=owner_keyboard(),
        parse_mode="Markdown",
    )


@router.callback_query(F.data == "prefix:set")
async def start_set_prefix(
    callback: CallbackQuery,
    state: FSMContext,
):
    if not is_owner(callback.from_user.id):
        await callback.answer("⛔ Только OWNER.", show_alert=True)
        return

    await state.set_state(PrefixStates.waiting_user_id)
    await callback.message.answer("Введи Telegram ID игрока:")
    await callback.answer()


@router.message(PrefixStates.waiting_user_id)
async def receive_prefix_user(
    message: Message,
    state: FSMContext,
):
    if not is_owner(message.from_user.id):
        await state.clear()
        return

    try:
        target_id = int((message.text or "").strip())
        if target_id <= 0:
            raise ValueError
    except ValueError:
        await message.answer("Введи корректный числовой Telegram ID.")
        return

    await state.update_data(target_id=target_id)
    await state.set_state(PrefixStates.waiting_prefix)
    await message.answer(
        "Введи новый префикс (от 1 до 32 символов).\n"
        "Отправь «отмена», чтобы прекратить действие."
    )


@router.message(PrefixStates.waiting_prefix)
async def receive_prefix(
    message: Message,
    state: FSMContext,
):
    if not is_owner(message.from_user.id):
        await state.clear()
        return

    prefix = (message.text or "").strip()

    if prefix.casefold() == "отмена":
        await state.clear()
        await message.answer("Назначение префикса отменено.")
        return

    if not 1 <= len(prefix) <= 32:
        await message.answer("Префикс должен содержать от 1 до 32 символов.")
        return

    data = await state.get_data()

    try:
        await set_user_prefix(
            user_id=data["target_id"],
            prefix=prefix,
            assigned_by=message.from_user.id,
        )

        await state.clear()
        await message.answer(
            f"✅ Префикс «{prefix}» назначен игроку "
            f"`{data['target_id']}`.",
            parse_mode="Markdown",
        )

    except Exception:
        logger.exception("Ошибка назначения префикса")
        await message.answer(
            "Не удалось назначить префикс. "
            "Проверь ID игрока и попробуй позже."
        )


@router.callback_query(F.data == "prefix:remove")
async def start_remove_prefix(
    callback: CallbackQuery,
    state: FSMContext,
):
    if not is_owner(callback.from_user.id):
        await callback.answer("⛔ Только OWNER.", show_alert=True)
        return

    await state.set_state(PrefixStates.waiting_remove_id)
    await callback.message.answer("Введи Telegram ID игрока:")
    await callback.answer()


@router.message(PrefixStates.waiting_remove_id)
async def receive_remove_id(
    message: Message,
    state: FSMContext,
):
    if not is_owner(message.from_user.id):
        await state.clear()
        return

    try:
        target_id = int((message.text or "").strip())
        if target_id <= 0:
            raise ValueError
    except ValueError:
        await message.answer("Введи корректный числовой Telegram ID.")
        return

    try:
        await remove_user_prefix(
            user_id=target_id,
            changed_by=message.from_user.id,
        )

        await state.clear()
        await message.answer(
            f"✅ Префикс игрока `{target_id}` снят.",
            parse_mode="Markdown",
        )

    except Exception:
        logger.exception("Ошибка снятия префикса")
        await message.answer("Не удалось снять префикс.")
