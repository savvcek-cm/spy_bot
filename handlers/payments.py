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

from services.payments import (
    create_payment,
    get_user_payments,
    submit_payment_evidence,
    PaymentError,
)

logger = logging.getLogger(__name__)

router = Router(name="payments")


PACKAGES = {
    "100": {"spins": 100, "rub": 30},
    "300": {"spins": 300, "rub": 90},
    "500": {"spins": 500, "rub": 150},
    "1000": {"spins": 1000, "rub": 300},
}


class PaymentStates(StatesGroup):
    waiting_evidence = State()


def payment_menu_keyboard():
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="💰 Купить шпины",
                    callback_data="payments:packages",
                )
            ],
            [
                InlineKeyboardButton(
                    text="📋 Мои платежи",
                    callback_data="payments:history",
                )
            ],
        ]
    )


def packages_keyboard():
    rows = []

    for package_id, package in PACKAGES.items():
        rows.append([
            InlineKeyboardButton(
                text=(
                    f"{package['spins']} шпинов — "
                    f"{package['rub']} ₽"
                ),
                callback_data=f"payments:buy:{package_id}",
            )
        ])

    rows.append([
        InlineKeyboardButton(
            text="⬅️ Назад",
            callback_data="payments:menu",
        )
    ])

    return InlineKeyboardMarkup(inline_keyboard=rows)


def evidence_keyboard(payment_id: int):
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="❌ Отменить отправку чека",
                    callback_data=f"payments:cancel:{payment_id}",
                )
            ]
        ]
    )


@router.message(F.text == "💳 Платежи")
async def payment_menu(message: Message, state: FSMContext):
    await state.clear()

    await message.answer(
        "💳 <b>Платежи Spy Bot</b>\n\n"
        "Здесь можно создать заявку на покупку шпинов "
        "и посмотреть историю платежей.\n\n"
        "Все оплаты проверяются сотрудниками вручную.",
        reply_markup=payment_menu_keyboard(),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "payments:menu")
async def return_payment_menu(
    callback: CallbackQuery,
    state: FSMContext,
):
    await state.clear()

    await callback.message.edit_text(
        "💳 <b>Платежи Spy Bot</b>\n\nВыбери действие:",
        reply_markup=payment_menu_keyboard(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "payments:packages")
async def show_packages(callback: CallbackQuery):
    await callback.message.edit_text(
        "💰 <b>Покупка шпинов</b>\n\n"
        "Выбери пакет:\n"
        "Курс: 1 шпин = 0.3 ₽",
        reply_markup=packages_keyboard(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("payments:buy:"))
async def buy_package(
    callback: CallbackQuery,
    state: FSMContext,
):
    package_id = callback.data.rsplit(":", 1)[-1]
    package = PACKAGES.get(package_id)

    if package is None:
        await callback.answer(
            "Неизвестный пакет.",
            show_alert=True,
        )
        return

    try:
        payment_id = await create_payment(
            buyer_id=callback.from_user.id,
            product_type="SPINS",
            product_description=(
                f"Покупка {package['spins']} шпинов"
            ),
            amount_rub=package["rub"],
            amount_spins=package["spins"],
            payment_method="manual",
        )

        await state.set_state(PaymentStates.waiting_evidence)
        await state.update_data(payment_id=payment_id)

        await callback.message.edit_text(
            f"🧾 <b>Заявка #{payment_id} создана</b>\n\n"
            f"Пакет: {package['spins']} шпинов\n"
            f"Сумма: {package['rub']} ₽\n\n"
            "Заявка создана, но оплата ещё не подтверждена.\n\n"
            "⚠️ Способ перевода и официальные реквизиты "
            "пока не настроены. Не отправляй деньги "
            "по неизвестным реквизитам.\n\n"
            "Если ты уже оплатил покупку через официальный "
            "канал проекта, отправь сюда чек, скриншот "
            "или документ. Иначе можешь отменить отправку.",
            reply_markup=evidence_keyboard(payment_id),
            parse_mode="HTML",
        )

    except Exception:
        logger.exception("Ошибка создания платежа")
        await callback.answer(
            "Не удалось создать заявку.",
            show_alert=True,
        )
        return

    await callback.answer("Заявка создана.")


@router.message(PaymentStates.waiting_evidence)
async def receive_evidence(
    message: Message,
    state: FSMContext,
):
    data = await state.get_data()
    payment_id = data.get("payment_id")

    if not payment_id:
        await state.clear()
        await message.answer(
            "Заявка не найдена. Начни создание платежа заново."
        )
        return

    evidence = None

    if message.photo:
        evidence = message.photo[-1].file_id
    elif message.document:
        evidence = message.document.file_id
    elif message.text:
        evidence = message.text.strip()

    if not evidence:
        await message.answer(
            "Отправь скриншот, документ или текстовое подтверждение."
        )
        return

    try:
        await submit_payment_evidence(
            payment_id=payment_id,
            buyer_id=message.from_user.id,
            evidence_reference=evidence,
            note="Подтверждение отправлено пользователем.",
        )

        await state.clear()

        await message.answer(
            f"✅ Подтверждение для заявки #{payment_id} отправлено.\n\n"
            "Платёж ожидает ручной проверки сотрудником. "
            "Шпины будут начислены только после подтверждения."
        )

    except PaymentError as error:
        await message.answer(str(error))

    except Exception:
        logger.exception("Ошибка отправки подтверждения оплаты")
        await message.answer(
            "Не удалось отправить подтверждение. Попробуй позже."
        )


@router.callback_query(F.data.startswith("payments:cancel:"))
async def cancel_evidence(
    callback: CallbackQuery,
    state: FSMContext,
):
    data = await state.get_data()
    payment_id = callback.data.rsplit(":", 1)[-1]

    if str(data.get("payment_id")) != payment_id:
        await callback.answer(
            "Эта заявка не связана с текущим действием.",
            show_alert=True,
        )
        return

    await state.clear()

    await callback.message.edit_text(
        "Отправка подтверждения отменена.\n"
        "Сама заявка на оплату не удалена.",
        reply_markup=payment_menu_keyboard(),
    )

    await callback.answer("Отменено")


@router.callback_query(F.data == "payments:history")
async def payment_history(callback: CallbackQuery):
    try:
        payments = await get_user_payments(
            user_id=callback.from_user.id,
            limit=15,
        )

        if not payments:
            text = "📋 У тебя пока нет платежей."
        else:
            lines = ["📋 <b>История платежей</b>"]

            for payment in payments:
                lines.append(
                    f"\n<b>#{payment['id']}</b> — "
                    f"{payment['amount_rub']} ₽\n"
                    f"Статус: {payment['status']}\n"
                    f"Товар: {payment['product_description']}"
                )

            text = "\n".join(lines)

        await callback.message.edit_text(
            text,
            reply_markup=payment_menu_keyboard(),
            parse_mode="HTML",
        )

    except Exception:
        logger.exception("Ошибка истории платежей")
        await callback.answer(
            "Не удалось загрузить историю.",
            show_alert=True,
        )
        return

    await callback.answer()
