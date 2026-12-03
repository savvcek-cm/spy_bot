import json

from aiogram import Router, F
from aiogram.types import CallbackQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder

from database.permissions import has_permission
from services.payments import (
    get_payment_evidence,
    get_pending_payments,
    get_payment,
    verify_payment,
    reject_payment,
)
from services.audit import record_staff_action

router = Router(name="admin_payments")


async def can_manage_payments(user_id: int) -> bool:
    return await has_permission(user_id, "payments.verify")


@router.callback_query(F.data == "admin:payments")
async def show_payments(callback: CallbackQuery):
    if not await can_manage_payments(callback.from_user.id):
        await callback.answer("Недостаточно прав.", show_alert=True)
        return

    payments = await get_pending_payments(limit=20)

    builder = InlineKeyboardBuilder()

    for payment in payments:
        builder.button(
            text=f"#{payment['id']} · {payment['amount_rub']} ₽",
            callback_data=f"admin:payment:{payment['id']}",
        )

    builder.button(
        text="↩️ Назад",
        callback_data="admin:menu",
    )
    builder.adjust(1)

    if not payments:
        await callback.message.edit_text(
            "📭 Нет платежей, ожидающих проверки.",
            reply_markup=builder.as_markup(),
        )
        await callback.answer()
        return

    lines = ["💳 <b>Платежи на проверке</b>\n"]

    for payment in payments:
        lines.append(
            f"#{payment['id']} — {payment['amount_rub']} ₽\n"
            f"Покупатель: {payment['buyer_name'] or payment['buyer_id']}\n"
            f"Товар: {payment['product_description']}"
        )

    await callback.message.edit_text(
        "\n\n".join(lines),
        reply_markup=builder.as_markup(),
        parse_mode="HTML",
    )
    await callback.answer()


# Решения регистрируются раньше обработчика просмотра платежа.
@router.callback_query(F.data.startswith("admin:payment:approve:"))
async def approve_payment(callback: CallbackQuery):
    await process_payment_decision(callback, approved=True)


@router.callback_query(F.data.startswith("admin:payment:reject:"))
async def reject_payment_handler(callback: CallbackQuery):
    await process_payment_decision(callback, approved=False)


async def process_payment_decision(
    callback: CallbackQuery,
    approved: bool,
):
    staff_id = callback.from_user.id

    if not await can_manage_payments(staff_id):
        await callback.answer("Недостаточно прав.", show_alert=True)
        return

    try:
        payment_id = int(callback.data.rsplit(":", 1)[1])
    except (ValueError, IndexError):
        await callback.answer(
            "Некорректный номер платежа.",
            show_alert=True,
        )
        return

    try:
        if approved:
            await verify_payment(
                payment_id=payment_id,
                staff_id=staff_id,
                note="Подтверждено сотрудником",
            )
        else:
            await reject_payment(
                payment_id=payment_id,
                staff_id=staff_id,
                reason="Отклонено сотрудником",
            )

    except Exception:
        await record_staff_action(
            actor_id=staff_id,
            action="payment_verification",
            target_id=payment_id,
            target_type="payment",
            details={"approved": approved},
            result="failure",
        )
        await callback.answer(
            "Не удалось обработать платёж.",
            show_alert=True,
        )
        return

    await record_staff_action(
        actor_id=staff_id,
        action="payment_approved" if approved else "payment_rejected",
        target_id=payment_id,
        target_type="payment",
        details={"approved": approved},
        result="success",
    )

    await callback.answer(
        "Платёж подтверждён." if approved else "Платёж отклонён.",
        show_alert=True,
    )

    await callback.message.edit_text(
        "📭 Платёж обработан. Обнови список, чтобы увидеть оставшиеся заявки.",
        reply_markup=InlineKeyboardBuilder().button(
            text="↩️ К платежам", callback_data="admin:payments"
        ).as_markup(),
    )


@router.callback_query(
    F.data.regexp(r"^admin:payment:\d+$")
)
async def show_payment_details(callback: CallbackQuery):
    if not await can_manage_payments(callback.from_user.id):
        await callback.answer("Недостаточно прав.", show_alert=True)
        return

    try:
        payment_id = int(callback.data.rsplit(":", 1)[1])
    except (ValueError, IndexError):
        await callback.answer(
            "Некорректный номер платежа.",
            show_alert=True,
        )
        return

    payment = await get_payment(payment_id)

    if payment is None:
        await callback.answer("Платёж не найден.", show_alert=True)
        return

    builder = InlineKeyboardBuilder()

    if payment["status"] in {
        "pending",
        "awaiting_verification",
    }:
        builder.button(
            text="✅ Подтвердить",
            callback_data=f"admin:payment:approve:{payment_id}",
        )
        builder.button(
            text="❌ Отклонить",
            callback_data=f"admin:payment:reject:{payment_id}",
        )

    builder.button(
        text="↩️ К платежам",
        callback_data="admin:payments",
    )
    builder.adjust(1)

    text = (
        f"💳 <b>Платёж #{payment['id']}</b>\n\n"
        f"Пользователь: <code>{payment['buyer_id']}</code>\n"
        f"Имя: {payment['buyer_name'] or 'Не указано'}\n"
        f"Товар: {payment['product_description']}\n"
        f"Сумма: {payment['amount_rub']} ₽\n"
        f"Начисление: {payment['amount_spins']} шпинов\n"
        f"Статус: <code>{payment['status']}</code>\n"
        f"Способ оплаты: {payment['payment_method'] or 'Не указан'}\n"
        f"Доказательство: {payment['payment_reference'] or 'Не приложено'}"
    )

    await callback.message.edit_text(
        text,
        reply_markup=builder.as_markup(),
        parse_mode="HTML",
    )

    evidence_payload = await get_payment_evidence(payment_id)
    if evidence_payload:
        try:
            evidence = json.loads(evidence_payload)
        except (TypeError, ValueError):
            evidence = {}

        screenshot_id = evidence.get("screenshot_file_id")
        pdf_id = evidence.get("pdf_file_id")
        if screenshot_id:
            await callback.message.answer_photo(
                photo=screenshot_id,
                caption=f"📷 Скриншот перевода · заявка #{payment_id}",
            )
        if pdf_id:
            await callback.message.answer_document(
                document=pdf_id,
                caption=f"📄 PDF-чек · заявка #{payment_id}",
            )

    await callback.answer()
