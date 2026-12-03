from __future__ import annotations

import html
import logging

from aiogram import Router, F
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)

from services.economy import (
    get_wallet,
    get_card_catalog,
    purchase_card,
    EconomyError,
)

logger = logging.getLogger(__name__)

router = Router(name="shop")


def shop_keyboard():
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🃏 Игровые карточки",
                    callback_data="shop:cards",
                )
            ],
            [
                InlineKeyboardButton(
                    text="💰 Мой баланс",
                    callback_data="shop:balance",
                )
            ],
            [
                InlineKeyboardButton(
                    text="👑 VIP",
                    callback_data="shop:vip",
                )
            ],
            [
                InlineKeyboardButton(
                    text="⬅️ Главное меню",
                    callback_data="menu:home",
                )
            ],
        ]
    )


def card_keyboard(card_id: str):
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🛒 Купить",
                    callback_data=f"shop:buy:{card_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text="⬅️ В магазин",
                    callback_data="shop:open",
                )
            ],
        ]
    )


def confirm_purchase_keyboard(card_id: str):
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ Подтвердить покупку",
                    callback_data=f"shop:confirm:{card_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text="❌ Отмена",
                    callback_data="shop:cards",
                )
            ],
        ]
    )


async def show_shop(callback: CallbackQuery):
    await callback.message.edit_text(
        "🛒 <b>Магазин Spy Bot</b>\n\n"
        "Покупай игровые карточки за шпины.\n"
        "Карточки дают дополнительные возможности, "
        "но не гарантируют победу.\n\n"
        "Выбери раздел:",
        reply_markup=shop_keyboard(),
        parse_mode="HTML",
    )


@router.message(F.text == "🛒 Магазин")
async def shop_menu(message: Message):
    await message.answer(
        "🛒 <b>Магазин Spy Bot</b>\n\n"
        "Покупай игровые карточки за шпины.\n"
        "Карточки дают дополнительные возможности, "
        "но не гарантируют победу.",
        reply_markup=shop_keyboard(),
        parse_mode="HTML",
    )


@router.callback_query(F.data.in_({"menu:shop", "shop:open"}))
async def open_shop(callback: CallbackQuery):
    try:
        await show_shop(callback)
    except Exception:
        logger.exception("Ошибка открытия магазина")
        await callback.answer(
            "Не удалось открыть магазин.",
            show_alert=True,
        )
        return

    await callback.answer()


@router.callback_query(F.data == "shop:balance")
async def show_balance(callback: CallbackQuery):
    try:
        wallet = await get_wallet(callback.from_user.id)

        await callback.message.edit_text(
            "<b>💰 Твой баланс</b>\n\n"
            f"Шпины: <b>{wallet['balance']}</b>\n"
            f"Всего заработано: {wallet['total_earned']}\n"
            f"Всего потрачено: {wallet['total_spent']}",
            reply_markup=shop_keyboard(),
            parse_mode="HTML",
        )

    except EconomyError as error:
        await callback.answer(str(error), show_alert=True)
        return

    except Exception:
        logger.exception("Ошибка получения баланса")
        await callback.answer(
            "Не удалось получить баланс.",
            show_alert=True,
        )
        return

    await callback.answer()


@router.callback_query(F.data == "shop:vip")
async def vip_placeholder(callback: CallbackQuery):
    await callback.answer(
        "🚧 VIP находится в разработке.",
        show_alert=True,
    )


@router.callback_query(F.data == "shop:cards")
async def show_cards(callback: CallbackQuery):
    try:
        cards = await get_card_catalog()

        if not cards:
            await callback.message.edit_text(
                "🃏 Сейчас карточек нет в продаже.",
                reply_markup=shop_keyboard(),
            )
            await callback.answer()
            return

        rows = []

        for card in cards:
            card_id = str(card["card_id"])
            title = str(card["title"])
            price = int(card["price_spins"])

            rows.append([
                InlineKeyboardButton(
                    text=f"{title} — {price} шпинов",
                    callback_data=f"shop:card:{card_id}",
                )
            ])

        rows.append([
            InlineKeyboardButton(
                text="⬅️ Назад",
                callback_data="shop:open",
            )
        ])

        await callback.message.edit_text(
            "<b>🃏 Игровые карточки</b>\n\n"
            "Выбери карточку, чтобы посмотреть описание:",
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=rows
            ),
            parse_mode="HTML",
        )

    except Exception:
        logger.exception("Ошибка загрузки карточек")
        await callback.answer(
            "Не удалось загрузить карточки.",
            show_alert=True,
        )
        return

    await callback.answer()


@router.callback_query(F.data.startswith("shop:card:"))
async def show_card(callback: CallbackQuery):
    card_id = callback.data.split(":", 2)[2]

    try:
        cards = await get_card_catalog()

        card = next(
            (
                item for item in cards
                if str(item["card_id"]) == card_id
            ),
            None,
        )

        if card is None:
            await callback.answer(
                "Карточка не найдена.",
                show_alert=True,
            )
            return

        title = html.escape(str(card["title"]))
        description = html.escape(str(card["description"]))
        price = int(card["price_spins"])

        await callback.message.edit_text(
            f"🃏 <b>{title}</b>\n\n"
            f"{description}\n\n"
            f"Стоимость: <b>{price} шпинов</b>",
            reply_markup=card_keyboard(card_id),
            parse_mode="HTML",
        )

    except Exception:
        logger.exception("Ошибка просмотра карточки")
        await callback.answer(
            "Не удалось открыть карточку.",
            show_alert=True,
        )
        return

    await callback.answer()


@router.callback_query(F.data.startswith("shop:buy:"))
async def prepare_purchase(callback: CallbackQuery):
    card_id = callback.data.split(":", 2)[2]

    try:
        cards = await get_card_catalog()

        card = next(
            (
                item for item in cards
                if str(item["card_id"]) == card_id
            ),
            None,
        )

        if card is None:
            await callback.answer(
                "Карточка недоступна.",
                show_alert=True,
            )
            return

        await callback.message.edit_text(
            "⚠️ <b>Подтверждение покупки</b>\n\n"
            f"Карточка: {html.escape(str(card['title']))}\n"
            f"Стоимость: <b>{int(card['price_spins'])} шпинов</b>\n\n"
            "После подтверждения шпины будут списаны "
            "с твоего баланса.\n\n"
            "Продолжить?",
            reply_markup=confirm_purchase_keyboard(card_id),
            parse_mode="HTML",
        )

    except Exception:
        logger.exception("Ошибка подготовки покупки")
        await callback.answer(
            "Не удалось подготовить покупку.",
            show_alert=True,
        )
        return

    await callback.answer()


@router.callback_query(F.data.startswith("shop:confirm:"))
async def confirm_purchase(callback: CallbackQuery):
    card_id = callback.data.split(":", 2)[2]

    try:
        await purchase_card(
            user_id=callback.from_user.id,
            card_id=card_id,
        )

        wallet = await get_wallet(callback.from_user.id)

        await callback.message.edit_text(
            "✅ <b>Покупка успешна!</b>\n\n"
            "Карточка добавлена в твой инвентарь.\n"
            f"Остаток: <b>{wallet['balance']} шпинов</b>",
            reply_markup=shop_keyboard(),
            parse_mode="HTML",
        )

    except EconomyError as error:
        await callback.answer(
            str(error)[:180],
            show_alert=True,
        )
        return

    except Exception:
        logger.exception("Ошибка покупки карточки")
        await callback.answer(
            "Не удалось совершить покупку.",
            show_alert=True,
        )
        return

    await callback.answer("Покупка завершена!")
