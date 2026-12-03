from aiogram import Router, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, CallbackQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder

from database.permissions import has_permission
from services.promocodes import (
    create_promo_code,
    deactivate_promo_code,
    list_promo_codes,
    PromoCodeError,
)
from services.audit import record_staff_action

router = Router(name="admin_promocodes")


class PromoCodeStates(StatesGroup):
    reward = State()
    activations = State()
    expiry = State()


async def can_manage_promos(user_id: int) -> bool:
    return await has_permission(user_id, "payments.create_promo")


@router.callback_query(F.data == "admin:promocodes")
async def show_promocodes(callback: CallbackQuery):
    if not await can_manage_promos(callback.from_user.id):
        await callback.answer("Недостаточно прав.", show_alert=True)
        return

    promos = await list_promo_codes(limit=30)

    builder = InlineKeyboardBuilder()
    builder.button(
        text="➕ Создать промокод",
        callback_data="admin:promo:create",
    )
    builder.button(
        text="📋 Обновить список",
        callback_data="admin:promocodes",
    )
    builder.button(
        text="↩️ Назад",
        callback_data="admin:menu",
    )
    builder.adjust(1)

    lines = ["🎟 **Управление промокодами**\n"]

    if not promos:
        lines.append("Промокодов пока нет.")
    else:
        for promo in promos:
            status = "Активен" if promo["is_active"] else "Отключён"
            lines.append(
                f"**#{promo['id']}** — {promo['reward_spins']} шпинов\n"
                f"Активации: {promo['activations_count']}/"
                f"{promo['max_activations']}\n"
                f"Статус: {status}"
            )

    await callback.message.edit_text(
        "\n\n".join(lines),
        reply_markup=builder.as_markup(),
        parse_mode="Markdown",
    )
    await callback.answer()


@router.callback_query(F.data == "admin:promo:create")
async def start_promo_creation(
    callback: CallbackQuery,
    state: FSMContext,
):
    if not await can_manage_promos(callback.from_user.id):
        await callback.answer("Недостаточно прав.", show_alert=True)
        return

    await state.clear()
    await state.set_state(PromoCodeStates.reward)

    await callback.message.edit_text(
        "🎟 **Создание промокода**\n\n"
        "Введи награду в шпинах. Например: `100`",
        parse_mode="Markdown",
    )
    await callback.answer()


@router.message(PromoCodeStates.reward)
async def receive_reward(message: Message, state: FSMContext):
    if not await can_manage_promos(message.from_user.id):
        await state.clear()
        await message.answer("Недостаточно прав.")
        return

    try:
        reward = int(message.text.strip())
        if not 1 <= reward <= 1_000_000:
            raise ValueError
    except (ValueError, AttributeError):
        await message.answer("Введи целое число от 1 до 1000000.")
        return

    await state.update_data(reward=reward)
    await state.set_state(PromoCodeStates.activations)

    await message.answer(
        "Сколько раз можно активировать промокод?\n"
        "Введи число от 1 до 1000000."
    )


@router.message(PromoCodeStates.activations)
async def receive_activations(message: Message, state: FSMContext):
    if not await can_manage_promos(message.from_user.id):
        await state.clear()
        await message.answer("Недостаточно прав.")
        return

    try:
        activations = int(message.text.strip())
        if not 1 <= activations <= 1_000_000:
            raise ValueError
    except (ValueError, AttributeError):
        await message.answer("Введи число от 1 до 1000000.")
        return

    await state.update_data(activations=activations)
    await state.set_state(PromoCodeStates.expiry)

    await message.answer(
        "Через сколько дней промокод истечёт?\n"
        "Введи число от 1 до 3650 или `0`, если срока нет.",
        parse_mode="Markdown",
    )


@router.message(PromoCodeStates.expiry)
async def receive_expiry(message: Message, state: FSMContext):
    staff_id = message.from_user.id

    if not await can_manage_promos(staff_id):
        await state.clear()
        await message.answer("Недостаточно прав.")
        return

    try:
        days = int(message.text.strip())
        if not 0 <= days <= 3650:
            raise ValueError
    except (ValueError, AttributeError):
        await message.answer("Введи число от 0 до 3650.")
        return

    data = await state.get_data()

    try:
        code = await create_promo_code(
            creator_id=staff_id,
            reward_spins=data["reward"],
            max_activations=data["activations"],
            expires_in_days=days or None,
        )
    except PromoCodeError as error:
        await state.clear()
        await message.answer(f"Не удалось создать промокод: {error}")
        return
    except Exception:
        await state.clear()
        await message.answer("Произошла ошибка при создании промокода.")
        return

    await record_staff_action(
        actor_id=staff_id,
        action="promo_created",
        target_type="promo_code",
        details={
            "reward_spins": data["reward"],
            "max_activations": data["activations"],
            "expires_in_days": days or None,
        },
        result="success",
    )

    await state.clear()

    await message.answer(
        "✅ **Промокод создан!**\n\n"
        f"Код: `{code}`\n"
        f"Награда: {data['reward']} шпинов\n"
        f"Активаций: {data['activations']}\n"
        f"Срок: {'Без ограничения' if days == 0 else str(days) + ' дн.'}\n\n"
        "Сохрани код: повторно показать его будет невозможно.",
        parse_mode="Markdown",
    )


@router.callback_query(F.data == "admin:promo:disable")
async def ask_promo_to_disable(callback: CallbackQuery):
    if not await can_manage_promos(callback.from_user.id):
        await callback.answer("Недостаточно прав.", show_alert=True)
        return

    await callback.message.edit_text(
        "Чтобы отключить промокод, отправь команду:\n"
        "`/disablepromo КОД`",
        parse_mode="Markdown",
    )
    await callback.answer()


@router.message(Command("disablepromo"))
async def disable_promo(message: Message):
    staff_id = message.from_user.id

    if not await can_manage_promos(staff_id):
        await message.answer("Недостаточно прав.")
        return

    parts = (message.text or "").split(maxsplit=1)

    if len(parts) != 2:
        await message.answer("Использование: /disablepromo КОД")
        return

    code = parts[1].strip()

    try:
        await deactivate_promo_code(
            creator_id=staff_id,
            code=code,
        )
    except PromoCodeError as error:
        await message.answer(str(error))
        return

    await record_staff_action(
        actor_id=staff_id,
        action="promo_deactivated",
        target_type="promo_code",
        details={"code_hash": "hidden"},
        result="success",
    )

    await message.answer("✅ Промокод отключён.")
